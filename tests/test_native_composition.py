"""Cross-consumer tests exercising the shipped CLI entrypoints with edited inputs."""

from ipaddress import ip_interface
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
NETWORK = Path("management-cluster/30-platform-infrastructure/networking")
TENANT = Path("tenant-clusters/tenant-a/30-platform-infrastructure/networking")
HOSTED = Path("management-cluster/60-hosted-clusters/tenant-a")
APPS = Path("00-argocd-bootstrap/apps")


def read(path):
    return yaml.safe_load(path.read_text())


def write(path, document):
    path.write_text(yaml.safe_dump(document, sort_keys=False))


def cli(script, *args, good=True):
    process = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                             cwd=ROOT, capture_output=True, text=True)
    if good and process.returncode:
        raise AssertionError(f"{script} failed: {process.stderr}")
    if not good and not process.returncode:
        raise AssertionError(f"{script} unexpectedly passed")
    return process


def render(root, path):
    cli("render-aci.py", "--root", root, "--output", path / "fabric")
    cli("render-ocp.py", "--root", root, "--output", path / "ocp")
    cli("render-ucs.py", "--root", root, "--output", path / "ucs")
    cli("render-gitops.py", "--root", root, "--output", path / "gitops")
    cli("validate-gitops-output.py", "--root", path / "gitops", "--platform-root", root)


class NativeComposition(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.inputs = self.work / "inputs"
        shutil.copytree(ROOT / "data", self.inputs / "data")
        shutil.copyfile(ROOT / "platform-release.yaml", self.inputs / "platform-release.yaml")

    def test_changed_site_inputs_drive_each_consumer(self):
        baseline = self.work / "baseline"
        render(self.inputs, baseline)
        self.assertFalse((self.inputs / ".git").exists())
        self.assertFalse((self.inputs / "generated").exists())

        cluster_path = self.inputs / "data/clusters/example-management.yaml"
        cluster = read(cluster_path)
        cluster["name"] = "example-renamed"
        cluster["tenants"]["tenant-a"]["replicas"] = 3
        write(cluster_path, cluster)
        net_path = self.inputs / "data/networks/example-site.yaml"
        networks = read(net_path)
        networks["management"]["vlan"] = 2500
        networks["management"]["cidrs"][1] = "2001:db8:40::/64"
        networks["tenants"]["tenant-a"]["workerLink"]["vlan"] = 2502
        networks["tenants"]["tenant-a"]["workerLink"]["cidrs"] = ["198.51.100.192/26", "2001:db8:41::/64"]
        networks["tenants"]["tenant-b"]["workerLink"].update({
            "vipPool": ["198.51.100.96/28", "2001:db8:31:2::/112"],
            "vip": ["198.51.100.97", "2001:db8:31:2::65"],
        })
        networks["fabric"]["asn"] = 64610
        networks["tenants"]["tenant-a"]["workerLink"]["asn"] = 64612
        write(net_path, networks)
        release_path = self.inputs / "platform-release.yaml"
        release = read(release_path)
        release["openshift"]["mirror"] = "mirror-alt.example.com:5000"
        write(release_path, release)

        changed = self.work / "changed"
        render(self.inputs, changed)
        g1, g2 = baseline / "gitops", changed / "gitops"
        api_app = Path("00-argocd-bootstrap/root-application.yaml")
        self.assertEqual(read(g1 / api_app)["metadata"]["name"], "example-management")
        self.assertEqual(read(g2 / api_app)["metadata"]["name"], "example-renamed")
        self.assertEqual(len(list((g2 / APPS).glob("*/*.yaml"))), 31)

        old_node = read(g1 / HOSTED / "workers/nodepool.yaml")["spec"]
        new_node = read(g2 / HOSTED / "workers/nodepool.yaml")["spec"]
        self.assertEqual((old_node["replicas"], new_node["replicas"]), (2, 3))
        self.assertEqual(new_node["release"]["image"], "mirror-alt.example.com:5000/openshift/release-images:site-approved-4.22")
        attachment = json.loads(read(g2 / HOSTED / "workers/network-attachment.yaml")["spec"]["config"])
        self.assertEqual(attachment["bridge"], "br-2502")
        underlay = read(g2 / NETWORK / "tenant-a/worker-bridge.yaml")["spec"]["desiredState"]["interfaces"][0]
        self.assertEqual(underlay["vlan"]["id"], 2502)
        speaker = read(g2 / TENANT / "bgp/bgp-cluster-config-bgp.yaml")["spec"]["bgpInstances"][0]
        self.assertEqual(speaker["localASN"], 64612)
        self.assertEqual({peer["peerASN"] for peer in speaker["peers"]}, {64610})
        self.assertEqual({peer["peerAddress"] for peer in speaker["peers"]},
                         {"198.51.100.193", "198.51.100.194", "2001:db8:41::1", "2001:db8:41::2"})
        api_nncp = next((g2 / NETWORK / "tenant-a").glob("*mgmt-1.yaml"))
        self.assertEqual(read(api_nncp)["spec"]["nodeSelector"]["kubernetes.io/hostname"], "example-renamed-mgmt-1")
        kea = read(g2 / NETWORK / "l2bridge/dhcp/tenant-a/dhcp-server-config.yaml")
        scope = json.loads(kea["data"]["kea-dhcp4.conf"])["Dhcp4"]["subnet4"][0]
        self.assertEqual(scope["subnet"], "198.51.100.192/26")
        self.assertEqual(scope["pools"], [{"pool": "198.51.100.208 - 198.51.100.239"}])

        access = read(changed / "fabric/example-renamed/access.yml")["apic"]["access_policies"]
        vlans = {row["from"] for row in access["vlan_pools"][0]["ranges"]}
        self.assertEqual(vlans, {2500, 2401, 2502, 2411, 2412})
        fabric = read(changed / "fabric/example-renamed/tenants.yml")
        tenant = fabric["apic"]["tenants"][0]
        profiles = tenant["l3outs"][0]["node_profiles"][0]["interface_profiles"]
        workers = [interface for profile in profiles if profile["name"].startswith("workers")
                   for interface in profile["interfaces"]]
        self.assertEqual({svi["vlan"] for svi in workers}, {2502})
        self.assertEqual({svi["ip"] for svi in workers}, {"198.51.100.193/26", "198.51.100.194/26"})
        self.assertEqual({svi["ip_shared"] for svi in workers}, {"2001:db8:41::1/64", "2001:db8:41::2/64"})
        interfaces = [interface for profile in profiles for interface in profile["interfaces"]]
        self.assertEqual(len(interfaces), len({(i["pod_id"], i["node_id"], i["vlan"]) for i in interfaces}))
        self.assertEqual(len(workers), 2)
        dhcp_gateway, = [item["data"] for item in scope["option-data"] if item["name"] == "routers"]
        self.assertEqual({str(ip_interface(svi["paths"][0]["floating_ip"]).ip) for svi in workers}, {dhcp_gateway})
        dhcp_vm = read(g2 / NETWORK / "l2bridge/dhcp/tenant-a/dhcp-server-vm.yaml")
        volumes = dhcp_vm["spec"]["template"]["spec"]["volumes"]
        cloud = next(volume["cloudInitNoCloud"] for volume in volumes if volume["name"] == "cloudinit")
        self.assertEqual(yaml.safe_load(cloud["networkData"])["ethernets"]["eth0"]["routes"][0]["via"], dhcp_gateway)
        self.assertEqual({(peer["local_as"], peer["remote_as"]) for svi in workers for peer in svi["bgp_peers"]},
                         {(64610, 64612)})
        fabric_mgmt = read(changed / "fabric/example-renamed/management.yml")["apic"]["tenants"][0]
        self.assertEqual(fabric_mgmt["bridge_domains"][0]["subnets"][1]["ip"], "2001:db8:40::1/64")

        self.assertFalse((changed / "ocp/example-management").exists())
        install = read(changed / "ocp/example-renamed/install-config.yaml")
        agent = read(changed / "ocp/example-renamed/agent-config.yaml")
        self.assertEqual(install["metadata"]["name"], "example-renamed")
        self.assertEqual(install["networking"]["machineNetwork"][1]["cidr"], "2001:db8:40::/64")
        self.assertEqual(agent["hosts"][0]["hostname"], "example-renamed-mgmt-1")
        self.assertEqual(agent["hosts"][0]["networkConfig"]["interfaces"][0]["ipv6"]["address"][0]["ip"],
                         "2001:db8:40::a")
        self.assertEqual(install["imageDigestSources"][0]["mirrors"],
                         ["mirror-alt.example.com:5000/openshift/release-images"])
        groups = read(changed / "ucs/ethernet_network_group.ezi.yaml")["example"]["policies"]["ethernet_network_group"]
        self.assertEqual({group["name"]: group["allowed_vlans"] for group in groups}, {
            "example-renamed-management": "2500", "example-renamed-tenant": "2401,2502,2411,2412",
        })
        pool = read(changed / "ucs/server.ezi.yaml")["example"]["profiles"]["server"]
        self.assertEqual(pool[0]["name"], agent["hosts"][0]["hostname"])
        config = read(changed / "ocp/example-renamed/manifests/ciliumconfig.yaml")
        self.assertNotIn("namespace", config["metadata"])
        self.assertFalse(config["spec"]["cni"]["exclusive"])
        self.assertEqual(config["spec"]["cni"]["confPath"], "/var/run/multus/cni/net.d")
        operator = read(changed / "ocp/example-renamed/manifests/cluster-network-02-config-local.yml")
        self.assertNotIn("networkType", operator["spec"])
        self.assertEqual(operator["spec"]["defaultNetwork"]["type"], "Cilium")
        for path in changed.rglob("*"):
            if path.suffix in {".yaml", ".yml"}:
                self.assertNotRegex(path.read_text(), r"[&*]id\d+", str(path))

    def test_guest_names_and_domain_bind_every_guest_api(self):
        default_gitops = self.work / "default"
        cli("render-gitops.py", "--root", self.inputs, "--output", default_gitops)

        cluster_path = self.inputs / "data/clusters/example-management.yaml"
        cluster = read(cluster_path)
        cluster["tenants"]["tenant-renamed"] = cluster["tenants"].pop("tenant-a")
        write(cluster_path, cluster)
        net_path = self.inputs / "data/networks/example-site.yaml"
        net = read(net_path)
        net["tenants"]["tenant-renamed"] = net["tenants"].pop("tenant-a")
        write(net_path, net)
        defaults_path = self.inputs / "data/defaults/example.yaml"
        defaults = read(defaults_path)
        defaults["baseDomain"] = "new.example.net"
        write(defaults_path, defaults)

        changed = self.work / "renamed"
        cli("render-gitops.py", "--root", self.inputs, "--output", changed)
        cli("validate-gitops-output.py", "--root", changed, "--platform-root", self.inputs)
        self.assertFalse((changed / "tenant-clusters/tenant-a").exists())
        for tree, domain, tenants in ((default_gitops, "example.com", ["tenant-a", "tenant-b"]),
                                      (changed, "new.example.net", ["tenant-renamed", "tenant-b"])):
            for tenant in tenants:
                guest = tree / "tenant-clusters" / tenant
                network = guest / "30-platform-infrastructure/networking"
                manager = read(network / "clife/deployment-clife-controller-manager.yaml")
                env = manager["spec"]["template"]["spec"]["containers"][0]["env"]
                self.assertEqual([entry["value"] for entry in env if entry["name"] == "KUBERNETES_SERVICE_HOST"],
                                 [f"api.{tenant}.{domain}"])
                self.assertEqual(read(network / "cilium/cilium-config.yaml")["spec"]["k8sServiceHost"],
                                 f"api.{tenant}.{domain}")
                host = read(guest / "70-user-apps/smoke/route.yaml")["spec"]["host"]
                self.assertEqual(host, f"web.apps.{tenant}.{domain}")
                hc = read(tree / "management-cluster/60-hosted-clusters" / tenant / "control-plane/hostedcluster.yaml")
                self.assertEqual(hc["spec"]["dns"]["baseDomain"], domain)
                self.assertFalse(hc["spec"]["platform"]["kubevirt"]["baseDomainPassthrough"])

    def test_semantics_reject_altered_output_without_using_checksums(self):
        gitops = self.work / "gitops"
        cli("render-gitops.py", "--root", self.inputs, "--output", gitops)
        nodepool = gitops / HOSTED / "workers/nodepool.yaml"
        doc = read(nodepool)
        doc["spec"]["replicas"] = 9
        write(nodepool, doc)
        result = cli("validate-gitops-output.py", "--root", gitops, "--platform-root", self.inputs, good=False)
        self.assertIn("NodePool ownership, replicas", result.stderr)
        doc["spec"]["replicas"] = 2
        write(nodepool, doc)

        child = gitops / APPS / "tenant-a/tenant-a-bgp.yaml"
        doc = read(child)
        doc["spec"]["destination"]["name"] = "tenant-b"
        write(child, doc)
        result = cli("validate-gitops-output.py", "--root", gitops, "--platform-root", self.inputs, good=False)
        self.assertIn("wrong destination", result.stderr)
        doc["spec"]["destination"]["name"] = "tenant-a"
        write(child, doc)

        clife = gitops / "tenant-clusters/tenant-b/30-platform-infrastructure/networking/clife/deployment-clife-controller-manager.yaml"
        doc = read(clife)
        env = doc["spec"]["template"]["spec"]["containers"][0]["env"]
        endpoint = next(entry for entry in env if entry["name"] == "KUBERNETES_SERVICE_HOST")
        endpoint["value"] = "api.tenant-a.example.com"
        write(clife, doc)
        result = cli("validate-gitops-output.py", "--root", gitops, "--platform-root", self.inputs, good=False)
        self.assertIn("CLIFE must target its own hosted API", result.stderr)
        endpoint["value"] = "api.tenant-b.example.com"
        write(clife, doc)

        nncp = gitops / NETWORK / "tenant-a/worker-bridge.yaml"
        doc = read(nncp)
        doc["spec"]["desiredState"]["interfaces"][0]["ipv6"]["enabled"] = True
        write(nncp, doc)
        result = cli("validate-gitops-output.py", "--root", gitops, "--platform-root", self.inputs, good=False)
        self.assertIn("Layer 2 only", result.stderr)

    def test_bad_input_never_writes_a_candidate(self):
        network = self.inputs / "data/networks/example-site.yaml"
        doc = read(network)
        doc["tenants"]["tenant-a"]["workerLink"]["vlan"] = doc["management"]["vlan"]
        write(network, doc)
        path = self.work / "bad-output"
        result = cli("render-gitops.py", "--root", self.inputs, "--output", path, good=False)
        self.assertIn("distinct VLANs", result.stderr)
        self.assertFalse(path.exists())

    def test_standalone_has_no_hosted_dependencies(self):
        path = self.work / "standalone"
        source = ROOT / "examples/standalone"
        cli("render-ocp.py", "--root", source, "--output", path)
        install = read(path / "example-standalone/install-config.yaml")
        self.assertEqual(install["controlPlane"]["replicas"], 1)
        self.assertEqual(install["platform"], {"none": {}})
        result = cli("render-gitops.py", "--root", source, "--output", self.work / "no-gitops", good=False)
        self.assertIn("exactly one management cluster", result.stderr)


if __name__ == "__main__":
    unittest.main()

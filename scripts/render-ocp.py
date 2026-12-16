#!/usr/bin/env python3
"""Render dual-stack OpenShift InstallConfig and AgentConfig from a resolved site."""

import argparse
import json
from pathlib import Path

import yaml

from artifacts import write_files, yaml_text
from gitops_renderer.network import bond
from resolver import cluster_network, resolve, text


def render_ocp_install(site, runtime=None):
    network_type = "Cilium" if site.role == "hcp-management" else "OVNKubernetes"
    pods = cluster_network(site.pod_networks)
    services = text(site.service_networks)
    install = {
        "apiVersion": "v1", "metadata": {"name": site.name}, "baseDomain": site.base_domain,
        "networking": {
            "networkType": network_type, "machineNetwork": [{"cidr": str(net)} for net in site.management.networks],
            "clusterNetwork": pods, "serviceNetwork": services,
        },
        "platform": {"baremetal": {"apiVIPs": text(site.api_vips), "ingressVIPs": text(site.ingress_vips)}}
        if len(site.nodes) == 3 else {"none": {}},
        "compute": [{"name": "worker", "replicas": 0}],
        "controlPlane": {"name": "master", "replicas": len(site.nodes)},
        "imageDigestSources": site.mirrors,
        "additionalTrustBundlePolicy": "Always",
        "additionalTrustBundle": "REGISTRY_CA_PLACEHOLDER",
        "pullSecret": "PULL_SECRET_PLACEHOLDER",
        "sshKey": "SSH_KEY_PLACEHOLDER",
    }
    if runtime:
        install.update(runtime)

    management = site.management_bond
    hosts = []
    for node in site.nodes:
        interfaces = [{"name": nic, "macAddress": mac}
                      for nic, mac in zip(management["members"], node["macs"])]
        hosts.append({
            "hostname": node["name"], "role": "master", "interfaces": interfaces,
            "rootDeviceHints": {"deviceName": node["rootDevice"]},
            "networkConfig": {
                "interfaces": [bond(management, site.management.cidr(node["offset"])),
                               *({"name": nic, "type": "ethernet", "state": "up"} for nic in management["members"])],
                "dns-resolver": {"config": {"server": site.defaults["dns"]}},
                "routes": {"config": [
                    {"destination": default, "next-hop-address": str(gateway),
                     "next-hop-interface": management["name"], "table-id": 254}
                    for default, gateway in zip(("0.0.0.0/0", "::/0"), site.gateways)
                ]},
            },
        })
    agent = {
        "apiVersion": "v1beta1", "kind": "AgentConfig", "metadata": {"name": site.name},
        "rendezvousIP": str(site.management.host(site.nodes[0]["offset"])[0]),
        "additionalNTPSources": site.defaults["ntp"], "hosts": hosts,
    }
    metadata = {
        "clusterName": site.name,
        "releaseRef": f"openshift-{site.release['openshift']['version']}",
        "ocpVersion": site.release["openshift"]["version"],
        "networkType": network_type, "releaseImage": site.release_image,
        "imageDelivery": {"mode": "mirrored", "registry": site.mirror,
                          "scopes": ["ocp-install-core"] + (["cilium-day1"] if site.tenants else [])},
        "hardwareInventory": "declared",
        "gitopsBootstrapPath": "00-argocd-bootstrap/root-application.yaml" if site.tenants else None,
        "nodes": [{"name": node["name"], "serial": node["serial"]} for node in site.nodes],
    }
    manifests = {"install-config.yaml": install, "agent-config.yaml": agent, "metadata.yaml": metadata}
    if network_type == "Cilium":
        metadata["ciliumDay1"] = {"version": site.release["isovalent"]["ciliumVersion"],
                                 "images": {"clife": site.release["isovalent"]["clife"]}}
        cilium = {
            "apiVersion": "cilium.io/v1alpha1", "kind": "CiliumConfig",
            "metadata": {"name": "ciliumconfig"},
            "spec": {
                "version": metadata["ciliumDay1"]["version"], "cluster": {"name": site.name},
                "k8sServiceHost": f"api-int.{site.name}.{site.base_domain}", "k8sServicePort": 6443,
                "kubeProxyReplacement": True, "socketLB": {"hostNamespaceOnly": True},
                "cni": {"binPath": "/var/lib/cni/bin", "confPath": "/var/run/multus/cni/net.d", "exclusive": False},
                "securityContext": {"privileged": True}, "bpf": {"masquerade": True},
                "ipv4": {"enabled": True}, "ipv6": {"enabled": True},
                "ipam": {"mode": "cluster-pool", "operator": {
                    "clusterPoolIPv4PodCIDRList": [pods[0]["cidr"]], "clusterPoolIPv4MaskSize": pods[0]["hostPrefix"],
                    "clusterPoolIPv6PodCIDRList": [pods[1]["cidr"]], "clusterPoolIPv6MaskSize": pods[1]["hostPrefix"],
                }},
                "enterprise": {
                    "featureGate": {"approved": ["EnterpriseBGPControlPlane", "BFD", "BGPRouteImport"]},
                    "bfd": {"enabled": True},
                    "bgpControlPlane": {"enabled": True, "routeImport": {"enabled": True}},
                },
            },
        }
        network = {
            "apiVersion": "operator.openshift.io/v1", "kind": "Network",
            "metadata": {"name": "cluster"},
            "spec": {"defaultNetwork": {"type": network_type}, "managementState": "Managed",
                     "clusterNetwork": pods, "serviceNetwork": services, "deployKubeProxy": False},
        }
        manifests.update({"manifests/ciliumconfig.yaml": cilium, "manifests/cluster-network-02-config-local.yml": network})
    return {name: yaml_text(body) for name, body in manifests.items()}


def _private_inputs(args, parser):
    if not args.executable:
        if any((args.pull_secret_file, args.ssh_key_file, args.registry_ca_file)):
            parser.error("runtime files are only accepted with --executable")
        return None
    if not all((args.cluster, args.pull_secret_file, args.ssh_key_file, args.registry_ca_file)) or args.dry_run:
        parser.error("--executable needs one cluster, private runtime files, and no --dry-run")
    root = args.root.resolve()
    paths = [file.resolve(strict=True) for file in (
        args.pull_secret_file, args.ssh_key_file, args.registry_ca_file,
    )]
    if args.output.resolve().is_relative_to(root) or any(path.is_relative_to(root) for path in paths):
        parser.error("runtime files and executable output must be outside the source checkout")
    try:
        secret = json.loads(paths[0].read_text())
    except (ValueError, UnicodeError):
        parser.error("pull-secret file must be valid JSON")
    ssh = paths[1].read_text().strip()
    ca = paths[2].read_text()
    if not isinstance(secret, dict) or not isinstance(secret.get("auths"), dict) or not secret["auths"]:
        parser.error("pull-secret file must contain an auths mapping")
    if len(ssh.splitlines()) != 1 or not ssh.startswith(("ssh-ed25519 ", "ssh-rsa ", "ecdsa-sha2-")):
        parser.error("SSH key must be a public OpenSSH key")
    certificate_header = "-----BEGIN " + "CERTIFICATE-----"
    if certificate_header not in ca or "PRIVATE KEY-----" in ca:
        parser.error("registry CA file must contain certificate material only")
    return {"pullSecret": json.dumps(secret), "sshKey": ssh, "additionalTrustBundle": ca}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cluster")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--executable", action="store_true")
    parser.add_argument("--pull-secret-file", type=Path)
    parser.add_argument("--ssh-key-file", type=Path)
    parser.add_argument("--registry-ca-file", type=Path)
    args = parser.parse_args()
    try:
        runtime = _private_inputs(args, parser)
        sites = [site for site in resolve(args.root) if not args.cluster or site.name == args.cluster]
        if not sites:
            raise ValueError("selected cluster is not declared")
        files = {
            (path if args.cluster else f"{site.name}/{path}"): content
            for site in sites for path, content in render_ocp_install(site, runtime).items()
        }
        if args.dry_run:
            for path, content in files.items():
                print(f"# {path}\n{content}")
        else:
            write_files(args.output, files, private=bool(runtime))
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()

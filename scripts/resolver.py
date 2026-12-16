"""Resolve a site once for Fabric, Compute and native GitOps."""

from dataclasses import dataclass
from ipaddress import ip_address, ip_network
from itertools import combinations
from pathlib import Path
import re
from urllib.parse import urlsplit

import yaml


class InputLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, (str, int)) or key in result:
                raise ValueError(f"invalid or duplicate YAML key at line {key_node.start_mark.line + 1}")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def read_yaml(path):
    value = yaml.load(path.read_text(), Loader=InputLoader)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name}: expected a mapping")
    return value


def name(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?", value):
        raise ValueError(f"{field}: expected a DNS label of at most 40 characters")
    return value


def integer(value, low, high, field):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{field}: expected an integer in {low}–{high}")
    return value


def dual(values, parse, field):
    if not isinstance(values, list) or len(values) != 2:
        raise ValueError(f"{field}: expected one IPv4 and one IPv6 value")
    values = tuple(parse(value) for value in values)
    if tuple(value.version for value in values) != (4, 6):
        raise ValueError(f"{field}: use IPv4 followed by IPv6")
    return values


def text(value):
    return [str(item) for item in value]


@dataclass(frozen=True)
class Link:
    vlan: int
    networks: tuple
    asn: int | None = None

    def host(self, offset):
        integer(offset, 1, self.networks[0].num_addresses - 2, "host offset")
        return tuple(network[offset] for network in self.networks)

    def cidr(self, offset):
        return [f"{address}/{network.prefixlen}" for address, network in zip(self.host(offset), self.networks)]

    @property
    def bridge(self):
        return f"br-{self.vlan}"

    @property
    def peers(self):
        return tuple(zip(self.host(1), self.host(2)))


@dataclass(frozen=True)
class Tenant:
    name: str
    api: Link
    worker: Link
    api_vips: tuple
    app_vips: tuple
    app_pools: tuple
    pod_networks: tuple
    service_networks: tuple
    api_node_offset: int
    dhcp_server_offset: int
    dhcp_range: tuple
    replicas: int

    @property
    def namespace(self):
        return f"clusters-{self.name}"

    @property
    def worker_namespace(self):
        return f"{self.namespace}-{self.name}"

    @property
    def attachment(self):
        return f"{self.name}-workers"

    @property
    def dhcp_namespace(self):
        return f"{self.name}-dhcp"


@dataclass(frozen=True)
class Site:
    name: str
    role: str
    base_domain: str
    nodes: tuple
    management: Link
    api_vips: tuple
    ingress_vips: tuple
    gateways: tuple
    pod_networks: tuple
    service_networks: tuple
    tenants: tuple
    management_bond: dict
    tenant_bond: dict
    fabric: dict
    defaults: dict
    release: dict

    @property
    def mirror(self):
        return self.release["openshift"]["mirror"]

    @property
    def minor(self):
        return self.release["openshift"]["minor"]

    @property
    def release_image(self):
        settings = self.release["openshift"]
        revision = (f"@{settings['releaseDigest']}" if "releaseDigest" in settings
                    else f":{settings['releaseTag']}")
        return f"{self.mirror}/openshift/release-images{revision}"

    @property
    def timescape_image(self):
        return f"{self.mirror}/{self.release['isovalent']['timescape']}"

    @property
    def mirrors(self):
        sources = {
            "quay.io/openshift-release-dev/ocp-release": "openshift/release-images",
            "quay.io/openshift-release-dev/ocp-v4.0-art-dev": "openshift/release",
            "containers.isovalent.com": "isovalent",
            "quay.io/isovalent": "quay.io/isovalent",
            "registry.access.redhat.com/ubi9/nginx-124": "redhat/ubi9/nginx-124",
        }
        return [{"source": source, "mirrors": [f"{self.mirror}/{target}"]} for source, target in sources.items()]

    def hostname(self, service, tenant):
        return f"{service}.{tenant.name}.{self.base_domain}"

    @property
    def nodes_names(self):
        return [node["name"] for node in self.nodes]


def link(value):
    return Link(integer(value["vlan"], 1, 4094, "VLAN"), dual(value["cidrs"], ip_network, "link CIDRs"),
                integer(value["asn"], 1, 4294967294, "local ASN") if "asn" in value else None)


def _tenant(tenant_name, cfg, networks, node_count):
    name(tenant_name, "tenant name")
    if len(tenant_name) > 24:
        raise ValueError("tenant name must fit the derived Kubernetes resource names")
    api = link(networks["apiLink"])
    worker = link(networks["workerLink"])
    if api.asn is None or worker.asn is None:
        raise ValueError(f"{tenant_name}: every peering link requires an ASN")
    cfg_api, cfg_worker = networks["apiLink"], networks["workerLink"]
    vip = dual(cfg_worker["vip"], ip_address, "app VIP")
    pools = dual(cfg_worker["vipPool"], ip_network, "app VIP pool")
    if any(address not in pool for address, pool in zip(vip, pools)):
        raise ValueError(f"{tenant_name}: application VIP must be in its allocated pool")
    offset = integer(cfg_api["nodeOffset"], 5, api.networks[0].num_addresses - node_count - 1, "API node offset")
    start, stop = cfg_worker["dhcpRange"]
    server = integer(cfg_worker["dhcpServerOffset"], 5, worker.networks[0].num_addresses - 2, "DHCP server offset")
    integer(start, 5, worker.networks[0].num_addresses - 2, "DHCP range start")
    integer(stop, start, worker.networks[0].num_addresses - 2, "DHCP range end")
    if start <= server <= stop:
        raise ValueError(f"{tenant_name}: DHCP server overlaps its lease pool")
    return Tenant(tenant_name, api, worker, dual(cfg_api["vip"], ip_address, "API VIP"), vip, pools,
                  dual(networks["podCidrs"], ip_network, "pod CIDRs"),
                  dual(networks["serviceCidrs"], ip_network, "Service CIDRs"), offset, server, (start, stop),
                  integer(cfg["replicas"], 0, 100, "worker replicas"))


def _check_topology(site):
    vlans = [site.management.vlan]
    asns = [site.fabric["asn"]]
    prefixes = [*site.management.networks, *site.pod_networks, *site.service_networks]
    for tenant in site.tenants:
        vlans.extend([tenant.api.vlan, tenant.worker.vlan])
        asns.extend([tenant.api.asn, tenant.worker.asn])
        prefixes.extend([*tenant.api.networks, *tenant.worker.networks, *tenant.pod_networks,
                         *tenant.service_networks, *tenant.app_pools,
                         *(ip_network(str(address)) for address in tenant.api_vips)])
    if len(set(vlans)) != len(vlans) or len(set(asns)) != len(asns):
        raise ValueError("management, tenant links and fabric require distinct VLANs and distinct BGP ASNs")
    for first, second in combinations(prefixes, 2):
        if first.version == second.version and first.overlaps(second):
            raise ValueError(f"overlapping networks {first} and {second}")
    addresses = [site.gateways, site.api_vips, site.ingress_vips,
                 *(site.management.host(node["offset"]) for node in site.nodes)]
    if len(set(addresses)) != len(addresses):
        raise ValueError("management gateways, VIPs and node addresses must be distinct")
    for network in [site.pod_networks, *(tenant.pod_networks for tenant in site.tenants)]:
        cluster_network(network)


def cluster_network(networks):
    result = []
    for network, host_prefix in zip(networks, (28, 64)):
        if network.prefixlen >= host_prefix:
            raise ValueError(f"{network}: pod network must contain multiple /{host_prefix} node prefixes")
        result.append({"cidr": str(network), "hostPrefix": host_prefix})
    return result


def resolve(root):
    root = Path(root)
    defaults = read_yaml(root / "data/defaults/example.yaml")
    release = read_yaml(root / "platform-release.yaml")
    domain = defaults["baseDomain"]
    if not isinstance(domain, str) or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", domain):
        raise ValueError("baseDomain: expected a DNS domain")
    for label in domain.split("."):
        name(label, "baseDomain label")
    url = urlsplit(defaults["repository"]["url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Argo source must be a credential-free HTTPS repository URL")
    name(defaults["repository"]["revision"], "Argo revision")
    minor = release["openshift"]["minor"]
    if (not re.fullmatch(r"4\.\d+", minor)
            or not re.fullmatch(re.escape(minor) + r"\.\d+", release["openshift"]["version"])):
        raise ValueError("OpenShift release version must match the declared minor")
    openshift = release["openshift"]
    if "releaseDigest" in openshift:
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", openshift["releaseDigest"]):
            raise ValueError("expected a SHA-256 OpenShift release image digest")
    elif not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}", openshift["releaseTag"]):
        raise ValueError("invalid OpenShift release image tag")
    if not re.fullmatch(r"[a-z0-9.-]+(?::[0-9]+)?", release["openshift"]["mirror"]):
        raise ValueError("expected a mirror hostname and optional port")
    fabrications = []
    for path in sorted((root / "data/clusters").glob("*.yaml")):
        selected = read_yaml(path)
        cluster_name = name(selected["name"], "cluster name")
        catalogue = name(selected["networkCatalogue"], "network catalogue")
        data = read_yaml(root / "data/networks" / f"{catalogue}.yaml")
        fabric, mgmt = data["fabric"], data["management"]
        integer(fabric["asn"], 1, 4294967294, "fabric ASN")
        integer(fabric["pod"], 1, 255, "fabric pod")
        if len(set(fabric["leafIds"])) != 2 or len(set(fabric["routerIds"])) != 2:
            raise ValueError("declare two fabric leaves and two router IDs")
        for leaf in fabric["leafIds"]:
            integer(leaf, 1, 4000, "fabric leaf")
        if any(ip_address(value).version != 4 for value in fabric["routerIds"]):
            raise ValueError("fabric router IDs must be IPv4 addresses")
        for port in fabric["serverPorts"]:
            integer(port, 1, 127, "fabric server port")
        management = link(mgmt)
        role = selected["role"]
        if role not in {"hcp-management", "standalone"}:
            raise ValueError("cluster role must be hcp-management or standalone")
        for bond in (selected["managementBond"], selected["tenantBond"]):
            if not re.fullmatch(r"bond[0-9]{1,3}", bond["name"]) or len(set(bond["members"])) != 2:
                raise ValueError("expected a distinct two-member Ethernet bond")
            for member in bond["members"]:
                name(member, "Ethernet NIC")
        if len(set(selected["managementBond"]["members"] + selected["tenantBond"]["members"])) != 4:
            raise ValueError("management and tenant uplinks must be distinct")
        nodes = tuple({**row, "offset": row["addressOffset"], "name": f"{cluster_name}-mgmt-{idx}"}
                      for idx, row in enumerate(selected["nodes"], 1))
        if len(nodes) not in ({3} if role == "hcp-management" else {1, 3}):
            raise ValueError("management requires three hosts; standalone supports one or three")
        for row in nodes:
            if len(row["macs"]) != 2 or any(not re.fullmatch(r"(?:[a-f0-9]{2}:){5}[a-f0-9]{2}", mac)
                                             for mac in row["macs"]):
                raise ValueError("two declared MACs per node are required")
        if len({mac for row in nodes for mac in row["macs"]}) != 2 * len(nodes):
            raise ValueError("node MACs must be unique")
        tenant_rows = selected.get("tenants", {})
        if (role == "hcp-management") != bool(tenant_rows):
            raise ValueError("declare tenants for a hosted management cluster only")
        tenants = tuple(_tenant(key, row, data["tenants"][key], len(nodes))
                        for key, row in sorted(tenant_rows.items()))
        site = Site(cluster_name, role, defaults["baseDomain"], nodes, management, management.host(mgmt["apiOffset"]),
                    management.host(mgmt["ingressOffset"]), management.host(mgmt["gatewayOffset"]),
                    dual(mgmt["podCidrs"], ip_network, "management pod CIDRs"),
                    dual(mgmt["serviceCidrs"], ip_network, "management Service CIDRs"),
                    tenants, selected["managementBond"], selected["tenantBond"], fabric, defaults, release)
        _check_topology(site)
        fabrications.append(site)
    if not fabrications or len({site.name for site in fabrications}) != len(fabrications):
        raise ValueError("declare at least one uniquely named cluster")
    return tuple(fabrications)


def management_site(sites):
    sites = [site for site in sites if site.role == "hcp-management"]
    if len(sites) != 1:
        raise ValueError("declare exactly one management cluster to render GitOps")
    return sites[0]

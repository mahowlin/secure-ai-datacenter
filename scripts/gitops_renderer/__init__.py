"""Render native Application units directly into the seven-band tree."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from artifacts import yaml_text
from resolver import read_yaml
from .network import LABEL, bfd, bgp_cluster, bgp_side, bond, nncp, resource
from .tenant import dhcp, hosted, tenant_units


ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP = "00-argocd-bootstrap"
WIRING = f"{BOOTSTRAP}/apps"
PARENT = "management-cluster"
NETWORK = f"{PARENT}/30-platform-infrastructure/networking"
LOCAL = "https://kubernetes.default.svc"
ARGO_NAMESPACE = "openshift-gitops"


@dataclass(frozen=True)
class ApplicationUnit:
    name: str
    folder: str
    documents: dict
    destination: str = "management"


def template(name):
    return read_yaml(ROOT / "templates" / "gitops" / f"{name}.yaml")


def _platform_units(site):
    operators = template("operators")
    operators["catalogsource-redhat-operators-local.yaml"] = resource(
        "operators.coreos.com/v1alpha1", "CatalogSource", "redhat-operators-local", {
            "displayName": "Mirrored Red Hat operators",
            "publisher": "Red Hat",
            "sourceType": "grpc",
            "image": f"{site.mirror}/{site.release['openshift']['operatorIndex']}:v{site.minor}",
            "grpcPodConfig": {"securityContextConfig": "restricted"},
        }, namespace="openshift-marketplace")

    mirrors = resource("config.openshift.io/v1", "ImageDigestMirrorSet", "platform-mirrors", {
        "imageDigestMirrors": [{**binding, "mirrorSourcePolicy": "NeverContactSource"} for binding in site.mirrors],
    })
    storage = resource("core.libopenstorage.org/v1", "StorageCluster", "example-storage", {
        "image": f"{site.mirror}/{site.release['images']['portworx']}",
        "csi": {"enabled": True}, "kvdb": {"internal": True},
        "storage": {"useAll": False, "devices": ["/dev/disk/by-id/site-approved-portworx-disk"]},
    }, namespace="portworx")
    worker_class = resource("storage.k8s.io/v1", "StorageClass", "example-portworx-rwo")
    worker_class.update({"provisioner": "pxd.portworx.com", "parameters": {"repl": "3"},
                         "reclaimPolicy": "Retain", "allowVolumeExpansion": True,
                         "volumeBindingMode": "WaitForFirstConsumer"})

    cert_manager = template("cert-manager")
    cert_manager["certificate.yaml"]["spec"]["dnsNames"] = [f"smoke.{site.base_domain}"]

    timescape = template("timescape")
    for container in timescape["statefulset-hubble-timescape-lite.yaml"]["spec"]["template"]["spec"]["containers"]:
        container["image"] = (site.release["isovalent"]["clickhouse"] if "clickhouse" in container["name"]
                              else site.timescape_image)

    policy = nncp(f"{site.tenant_bond['name']}-tenant-transport", {LABEL: "enabled"}, [bond(site.tenant_bond)])
    return [
        ApplicationUnit("platform-operators", f"{PARENT}/10-operators/install", operators),
        ApplicationUnit("platform-operands", f"{PARENT}/10-operators/operands", template("operands")),
        ApplicationUnit("platform-image-mirrors", f"{PARENT}/20-openshift-platform/node-config",
                        {"image-digest-mirror-set.yaml": mirrors}),
        ApplicationUnit("cert-manager-example", f"{PARENT}/20-openshift-platform/cert-manager", cert_manager),
        ApplicationUnit("portworx-example", f"{PARENT}/30-platform-infrastructure/storage/portworx", {
            "namespace.yaml": resource("v1", "Namespace", "portworx"),
            "storage-class-filesystem.yaml": worker_class, "storage-cluster.yaml": storage,
        }),
        ApplicationUnit("underlay-bond", f"{NETWORK}/underlay", {"bond.yaml": policy}),
        ApplicationUnit("tetragon-example", f"{PARENT}/40-runtime-security/tetragon", template("tetragon")),
        ApplicationUnit("management-monitoring", f"{PARENT}/50-observability/monitoring", template("monitoring")),
        ApplicationUnit("timescape-lite", f"{PARENT}/50-observability/timescape", timescape),
        ApplicationUnit("sealed-secrets-example", "sealed-secrets",
                        {"namespace.yaml": resource("v1", "Namespace", "sealed-secrets")}),
    ]


def _management_peering(site):
    objects = {"bfd-profile.yaml": bfd()}
    instances = []
    for tenant in site.tenants:
        instance, documents = bgp_side(site, tenant, management=True)
        instances.append(instance)
        objects.update(documents)
    selector = {"matchExpressions": [{
        "key": "kubernetes.io/hostname", "operator": "In", "values": site.nodes_names,
    }]}
    objects["cluster-config.yaml"] = bgp_cluster("mgmt-kubeapi-bgp", selector, instances, 1)
    return ApplicationUnit("management-bgp", f"{NETWORK}/peering", objects)


def application(site, name, path, destination, *, root=False):
    selector = {"server": LOCAL} if destination == "management" else {"name": destination}
    return resource("argoproj.io/v1alpha1", "Application", name, {
        "project": "default",
        "source": {"repoURL": site.defaults["repository"]["url"],
                   "targetRevision": site.defaults["repository"]["revision"],
                   "path": path},
        "destination": {**selector, "namespace": ARGO_NAMESPACE if root else "default"},
    }, namespace=ARGO_NAMESPACE)


def render_native_gitops(site):
    """Emit kube-native files from resolved data, including manual Argo wiring."""
    from .network import underlay

    units = [*_platform_units(site), _management_peering(site)]
    for tenant in site.tenants:
        units.extend([
            ApplicationUnit(f"{tenant.name}-underlay", f"{NETWORK}/{tenant.name}", underlay(site, tenant)),
            ApplicationUnit(f"{tenant.name}-dhcp", f"{NETWORK}/l2bridge/dhcp/{tenant.name}",
                            dhcp(site, tenant, template("dhcp-machine"))),
            *(ApplicationUnit(f"{tenant.name}-{step}",
                               f"{PARENT}/60-hosted-clusters/{tenant.name}/{step}", documents)
              for step, documents in hosted(site, tenant).items()),
            *(ApplicationUnit(f"{tenant.name}-{step}", folder, documents, tenant.name)
              for step, folder, documents in tenant_units(site, tenant, template)),
        ])

    files = {}

    def add(path, document):
        if path in files:
            raise ValueError(f"duplicate output ownership: {path}")
        files[path] = yaml_text(document)

    for unit in units:
        wiring = f"{WIRING}/{unit.destination}/{unit.name}.yaml"
        add(wiring, application(site, unit.name, unit.folder, unit.destination))
        for filename, document in unit.documents.items():
            add(f"{unit.folder}/{filename}", document)

    add(f"{BOOTSTRAP}/root-application.yaml", application(site, site.name, WIRING, "management", root=True))
    add(f"{WIRING}/kustomization.yaml", {
        "apiVersion": "kustomize.config.k8s.io/v1beta1", "kind": "Kustomization",
        "resources": ["management/platform-operators.yaml"],
    })
    notes = {
        f"{NETWORK}/l2bridge/dhcp": "dhcp",
        f"{PARENT}/30-platform-infrastructure/registry": "registry",
        f"{PARENT}/30-platform-infrastructure/storage": "storage",
        f"{PARENT}/20-openshift-platform/secrets": "secrets",
        "sealed-secrets": "sealed-secrets",
    }
    for folder, source in notes.items():
        path = ROOT / "templates" / "gitops" / f"{source}.md"
        note = path.read_text()
        if source == "dhcp":
            tenants = ", ".join(f"[{tenant.name}]({tenant.name}/)" for tenant in site.tenants)
            note = note.replace("@TENANT_LINKS@", tenants)
        files[f"{folder}/README.md"] = note
    return {PurePosixPath(path): data for path, data in files.items()}

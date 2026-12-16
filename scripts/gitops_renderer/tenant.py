"""Produce hosted control planes, KubeVirt workers, DHCP and tenant overlays."""

import json

import yaml

from resolver import cluster_network, text
from .network import API_LABEL, SERVICE_POOL_LABEL, advertisement, bgp_cluster, bgp_side, pool, resource, wave


def attachment(tenant, namespace, annotations=None):
    config = {"cniVersion": "0.3.1", "name": tenant.attachment,
              "type": "cnv-bridge", "bridge": tenant.worker.bridge}
    return resource("k8s.cni.cncf.io/v1", "NetworkAttachmentDefinition", tenant.attachment,
                    {"config": json.dumps(config, separators=(",", ":"))}, namespace=namespace,
                    annotations=annotations)


def hosted(site, tenant):
    release = {"image": site.release_image}
    services = [
        {"service": service, "servicePublishingStrategy": {
            "type": "Route", "route": {"hostname": site.hostname(prefix, tenant)},
        }} for service, prefix in (("APIServer", "api"), ("OAuthServer", "oauth"),
                                  ("Konnectivity", "konnectivity"), ("Ignition", "ignition"))
    ]
    control = resource("hypershift.openshift.io/v1beta1", "HostedCluster", tenant.name, {
        "additionalTrustBundle": {"name": "registry-ca-bundle"},
        "configuration": {"operatorhub": {"disableAllDefaultSources": True}},
        "dns": {"baseDomain": site.base_domain},
        "imageContentSources": site.mirrors,
        "infrastructureAvailabilityPolicy": "HighlyAvailable",
        "networking": {
            "clusterNetwork": cluster_network(tenant.pod_networks),
            "networkType": "Other", "serviceNetwork": [{"cidr": str(net)} for net in tenant.service_networks],
        },
        "platform": {"type": "KubeVirt", "kubevirt": {"baseDomainPassthrough": False}},
        "pullSecret": {"name": "pull-secret"}, "release": release,
        "services": services, "sshKey": {"name": "ssh-key"},
    }, namespace=tenant.namespace, annotations=wave(10))

    storage = site.defaults["storage"]
    nodepool = resource("hypershift.openshift.io/v1beta1", "NodePool", tenant.attachment, {
        "clusterName": tenant.name, "replicas": tenant.replicas, "release": release,
        "management": {"autoRepair": False, "inPlace": {"maxUnavailable": 1}, "upgradeType": "InPlace"},
        "platform": {"type": "KubeVirt", "kubevirt": {
            "additionalNetworks": [{"name": tenant.attachment}], "attachDefaultNetwork": False,
            "compute": {"cores": storage["workerCores"], "memory": storage["workerMemory"]},
            "rootVolume": {"type": "Persistent", "persistent": {
                "accessModes": ["ReadWriteMany"], "size": storage["workerSize"],
                "storageClass": storage["worker"], "volumeMode": "Block",
            }},
        }},
    }, namespace=tenant.namespace, annotations=wave(11))

    vip_name = f"control-plane-ingress-{tenant.name}"
    selector = {"matchLabels": {API_LABEL: tenant.name}}
    return {
        "prerequisites": {"namespace.yaml": resource("v1", "Namespace", tenant.namespace)},
        "control-plane": {
            "hostedcluster.yaml": control,
            f"lb-ip-pool-{vip_name}-vip-pool.yaml": pool(f"{vip_name}-vip-pool", selector, [
                f"{ip}/{ip.max_prefixlen}" for ip in tenant.api_vips], 2),
            f"bgp-advertisement-{vip_name}-advertisement.yaml": advertisement(
                f"{vip_name}-advertisement", f"{vip_name}-kube-api-peering", selector, None, 2),
        },
        "workers": {
            "network-attachment.yaml": attachment(tenant, tenant.worker_namespace, {
                **wave(-1), "gitops.example.com/guest-default-route": "true",
                "gitops.example.com/peering-subnet-dhcp": "true",
            }),
            "nodepool.yaml": nodepool,
        },
    }


def dhcp(site, tenant, vm):
    namespace = tenant.dhcp_namespace
    vue = vm["spec"]["template"]["spec"]
    vm["metadata"]["namespace"] = namespace
    vue["networks"][0]["multus"]["networkName"] = tenant.attachment
    guest = {
        "version": 2, "ethernets": {"eth0": {
            "dhcp4": False, "dhcp6": False, "accept-ra": False,
            "addresses": [tenant.worker.cidr(tenant.dhcp_server_offset)[0]],
            "routes": [{"to": "default", "via": str(tenant.worker.host(3)[0])}],
        }},
    }
    next(item for item in vue["volumes"] if item["name"] == "cloudinit")["cloudInitNoCloud"]["networkData"] = (
        yaml.safe_dump(guest, sort_keys=False))
    pool_start, pool_end = [tenant.worker.host(offset)[0] for offset in tenant.dhcp_range]
    kea = {"Dhcp4": {
        "interfaces-config": {"interfaces": ["eth0"]},
        "lease-database": {"type": "memfile", "persist": True, "name": "/var/lib/kea/kea-leases4.csv"},
        "valid-lifetime": 3600, "renew-timer": 900, "rebind-timer": 1800,
        "subnet4": [{"id": 1, "subnet": str(tenant.worker.networks[0]),
                     "pools": [{"pool": f"{pool_start} - {pool_end}"}],
                     "option-data": [
                         {"name": "routers", "data": str(tenant.worker.host(3)[0])},
                         {"name": "domain-name-servers", "data": ", ".join(
                             value for value in site.defaults["dns"] if ":" not in value)},
                     ]}],
    }}
    config = resource("v1", "ConfigMap", "kea-dhcp4", namespace=namespace)
    config["data"] = {"kea-dhcp4.conf": json.dumps(kea, indent=2) + "\n"}
    claim = resource("v1", "PersistentVolumeClaim", "dhcp-lease-state", {
        "accessModes": ["ReadWriteOnce"], "volumeMode": "Block",
        "storageClassName": site.defaults["storage"]["worker"],
        "resources": {"requests": {"storage": "2Gi"}},
    }, namespace=namespace, annotations={"argocd.argoproj.io/sync-options": "Prune=false,Delete=false"})
    return {
        "namespace.yaml": resource("v1", "Namespace", namespace),
        "dhcp-server-network.yaml": attachment(tenant, namespace),
        "dhcp-server-pvc.yaml": claim, "dhcp-server-config.yaml": config, "dhcp-server-vm.yaml": vm,
    }


def tenant_units(site, tenant, template):
    network = f"tenant-clusters/{tenant.name}/30-platform-infrastructure/networking"
    clife = template("clife")
    containers = clife["deployment-clife-controller-manager.yaml"]["spec"]["template"]["spec"]["containers"]
    manager = next(container for container in containers if container["name"] == "manager")
    manager["image"] = site.release["isovalent"]["clife"]
    manager["env"].append({"name": "KUBERNETES_SERVICE_HOST", "value": site.hostname("api", tenant)})
    cilium = template("cilium-config")
    v4, v6 = text(tenant.pod_networks)
    cilium["spec"].update({
        "cluster": {"name": tenant.name},
        "k8sServiceHost": site.hostname("api", tenant),
        "ipam": {"mode": "cluster-pool", "operator": {
            "clusterPoolIPv4PodCIDRList": [v4], "clusterPoolIPv4MaskSize": 28,
            "clusterPoolIPv6PodCIDRList": [v6], "clusterPoolIPv6MaskSize": 64,
        }},
    })
    guest_network = resource("operator.openshift.io/v1", "Network", "cluster", {
        "clusterNetwork": cluster_network(tenant.pod_networks), "serviceNetwork": text(tenant.service_networks),
        "defaultNetwork": {"type": "Cilium"}, "deployKubeProxy": False, "managementState": "Managed",
    })

    instance, documents = bgp_side(site, tenant, management=False)
    documents["bgp-cluster-config-bgp.yaml"] = bgp_cluster(
        f"{tenant.name}-bgp", {"matchLabels": {"kubernetes.io/os": "linux"}}, [instance], 20)
    ingress = f"{tenant.name}-ingress"
    selector = {"matchLabels": {SERVICE_POOL_LABEL: ingress}}
    documents[f"bgp-advertisement-{tenant.attachment}-advertisement.yaml"] = advertisement(
        f"{tenant.attachment}-advertisement", instance["name"], selector, tenant.worker.asn, 20)

    service = resource("v1", "Service", "router-apps-default", {
        "type": "LoadBalancer", "ipFamilyPolicy": "RequireDualStack", "ipFamilies": ["IPv4", "IPv6"],
        "externalTrafficPolicy": "Local", "loadBalancerClass": "io.cilium/bgp-control-plane",
        "ports": [{"name": name, "port": port, "protocol": "TCP", "targetPort": name}
                  for name, port in (("http", 80), ("https", 443))],
        "selector": {"ingresscontroller.operator.openshift.io/deployment-ingresscontroller": "default"},
    }, namespace="openshift-ingress", labels={SERVICE_POOL_LABEL: ingress},
        annotations={**wave(22), "lbipam.cilium.io/ips": ",".join(text(tenant.app_vips)),
                     "gitops.example.com/apps-wildcard": f"*.apps.{tenant.name}.{site.base_domain}"})
    ingress_controller = resource("operator.openshift.io/v1", "IngressController", "default", {
        "replicas": 2,
        "nodePlacement": {"nodeSelector": {"matchLabels": {"node-role.kubernetes.io/worker": ""}}},
    }, namespace="openshift-ingress-operator",
        annotations={"argocd.argoproj.io/sync-options": "ServerSideApply=false,Prune=false,Delete=false"})

    smoke = template("smoke")
    smoke["deployment.yaml"]["spec"]["template"]["spec"]["containers"][0]["image"] = site.release["images"]["smoke"]
    smoke["route.yaml"]["spec"]["host"] = f"web.apps.{tenant.name}.{site.base_domain}"
    return [
        ("clife", f"{network}/clife", clife),
        ("cilium", f"{network}/cilium", {"cilium-config.yaml": cilium, "network.yaml": guest_network}),
        ("bgp", f"{network}/bgp", documents),
        ("ingress", f"{network}/ingress", {
            "ingresscontroller-default.yaml": ingress_controller,
            f"lb-ip-pool-lb-ipam-{ingress}.yaml": pool(f"lb-ipam-{ingress}", selector, tenant.app_pools, 21,
                                                     {SERVICE_POOL_LABEL: ingress, "traffic-class": "ingress"}),
            "service-router-apps-default.yaml": service,
        }),
        ("smoke", f"tenant-clusters/{tenant.name}/70-user-apps/smoke", smoke),
    ]

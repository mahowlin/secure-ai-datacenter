# Manual GitLab and Argo CD rollout

## Bootstrap

1. Set the deployment repository URL and revision in [site defaults](../data/defaults/example.yaml), then render into a fresh output directory. Import the rendered GitOps paths into a **private** GitLab deployment repo. The full HTTPS clone URL should end in .git. Supply only site-qualified chart/image references and actual addressing. Stage mirror trust and the approved management Isovalent Enterprise Platform (Cilium 1.19) installation. On the management cluster, install the mirrored GitOps operator first. The operator folder is the reference for CatalogSource and Subscription inputs. If bootstrapping from an empty OLM configuration, apply the CatalogSource, wait for READY, then apply the GitOps Subscription and approve its inspected InstallPlan.
2. Connect Argo CD to GitLab with the site CA and a least-privilege read-only deployment credential. Keep it out of the repo. Confirm the GitLab repository connection in **Settings → Repositories**. Wait for the Application CRD and Argo server deployment, then apply the [root](../generated/repos/secure-ai-gitops/00-argocd-bootstrap/root-application.yaml) against the management context.
3. In the UI choose **Applications → example-management → Refresh → Diff**. Confirm that the root is adding only the intended child. Select **Sync**, inspect the revision and keep pruning off. This sync registers the child Application. It does not apply the child's workload.

~~~bash
MGMT=example-management
ARGO=openshift-gitops
oc --context "$MGMT" wait crd/applications.argoproj.io --for=condition=Established --timeout=10m
oc --context "$MGMT" -n "$ARGO" rollout status deployment/openshift-gitops-server --timeout=10m
oc --context "$MGMT" apply -f 00-argocd-bootstrap/root-application.yaml
argocd app get example-management --refresh
argocd app diff example-management
argocd app sync example-management
oc --context "$MGMT" -n "$ARGO" get applications
~~~

## Promote one layer

Open a GitLab merge request adding only the next entry to [apps/kustomization.yaml](../generated/repos/secure-ai-gitops/00-argocd-bootstrap/apps/kustomization.yaml) under resources. For example, after the operator gate, add management/platform-operands.yaml. Run Kustomize against that folder to confirm the new child set. Merge the reviewed MR, record its SHA and manually refresh, Diff and sync the **root**. Open the **child**, inspect its source path, destination, Diff and exact revision, then choose **Sync** with pruning disabled. Repeat only after the actual API readiness check for that layer passes. Keep previously enrolled entries. The optional entries follow the same procedure after their prerequisites pass.

~~~bash
kustomize build 00-argocd-bootstrap/apps
APP=platform-operands
argocd app get "$APP" --refresh
argocd app diff "$APP"
argocd app sync "$APP"
argocd app wait "$APP" --sync --operation --timeout 600
oc --context "$MGMT" -n "$ARGO" get app "$APP"   -o jsonpath='{.status.sync.revision}{" "}{.status.sync.status}{" "}{.status.operationState.phase}{" "}{.status.health.status}{"\n"}'
~~~

Compare the revision to the reviewed SHA and require Synced and Succeeded. Investigate Degraded, Progressing or comparison errors in the Application tree. Look up OLM conditions and workload readiness below even if Argo reports Healthy. Record timestamp, app, SHA, target and actual output at each gate. Avoid applying the same object from Git and a second owning Application.

## Management and fabric

| Order | Child Application | Required observation |
| --- | --- | --- |
| 1 | platform-operators | CatalogSource READY. Approve only the reviewed InstallPlan of each desired Subscription. Wait for CSVs Succeeded. |
| 2 | platform-operands | MCE and HyperConverged Available, NMState running, HostedCluster/NodePool/NAD CRDs established. Inspect the admitted HyperShift operator security context. Use the supported release correction for any seccomp mismatch. |
| 3 | platform-image-mirrors | Review node availability, PDBs, drain capacity and MCP state before approving new mirror config. After sync, wait for MCP Updated, and prove a mirrored pull by digest. |
| 4 | portworx-example, or site CSI | CSI driver, storage cluster and StorageProfile ready. Confirm the intended Block claim access mode. |
| 5 | underlay-bond, both tenant underlays, then management-bgp | Label only the intended hosts, confirm the bond and worker bridge on those nodes, and check both management BGP transports to the fabric. The management peers for both tenants are declared together. Bind both tenant API underlays before enrolling management-bgp, or render a one-tenant site from inputs that select a single tenant. |
| 6 | tenant-a-dhcp, or external DHCP | Worker-VLAN lease, renew and default route. Confirm IPv6 RA independently. |
| 7 | tenant-a-prerequisites, then tenant-a-control-plane | Supply scoped Secrets and CA in the created namespace, sync HostedCluster, and verify core control plane Deployment readiness and API Route/VIP. |
| 8 | tenant-a-workers | Worker NAD exists in the generated HostedControlPlane namespace, VMs start and their boot volumes bind. Register the guest and install CNI before requiring Kubernetes node readiness. |

~~~bash
oc --context "$MGMT" -n openshift-marketplace get catalogsource redhat-operators-local   -o jsonpath='{.status.connectionState.lastObservedState}{"\n"}'
oc --context "$MGMT" -n multicluster-engine get subscription,installplan,csv
PLAN=$(oc --context "$MGMT" -n openshift-cnv get subscription kubevirt-hyperconverged   -o jsonpath='{.status.installPlanRef.name}')
oc --context "$MGMT" -n openshift-cnv get installplan "$PLAN" -o yaml
# Approve this exact plan only after checking owner and contents.
oc --context "$MGMT" -n openshift-cnv patch installplan "$PLAN" --type merge -p '{"spec":{"approved":true}}'
oc --context "$MGMT" wait crd/hostedclusters.hypershift.openshift.io --for=condition=Established --timeout=10m
oc --context "$MGMT" get multiclusterengine
oc --context "$MGMT" -n openshift-cnv wait hyperconverged/kubevirt-hyperconverged --for=condition=Available --timeout=15m
oc --context "$MGMT" -n hypershift rollout status deployment/operator --timeout=5m
oc --context "$MGMT" -n hypershift get deployment/operator   -o jsonpath='{.spec.template.spec.securityContext.seccompProfile.type}{"\n"}'
oc --context "$MGMT" get mcp,pdb -A
oc --context "$MGMT" wait mcp/master --for=condition=Updated --timeout=30m
oc --context "$MGMT" label node example-management-mgmt-1 example-management-mgmt-2   example-management-mgmt-3 gitops.example.com/transport=enabled
oc --context "$MGMT" get nncp,nnce
cilium --context "$MGMT" -n cilium bgp peers
~~~

Confirm that the management ingress setup allows the hosted control plane to create its router LoadBalancer Service. Verify that controller-owned Service before adding the selector label and dual-stack VIP request. Align both DNS A and AAAA records and the API certificate with the actual reachable VIPs. A missing IPv6 allocation is a stop for dual-stack acceptance.

~~~bash
HC_NS=clusters-tenant-a
HCP_NS=clusters-tenant-a-tenant-a
oc --context "$MGMT" -n "$HC_NS" get secret pull-secret ssh-key -o name
oc --context "$MGMT" -n "$HC_NS" get configmap registry-ca-bundle -o name
oc --context "$MGMT" -n "$HCP_NS" get svc router -o yaml
oc --context "$MGMT" -n "$HCP_NS" label svc router gitops.example.com/control-plane-ingress=tenant-a --overwrite
oc --context "$MGMT" -n "$HCP_NS" annotate svc router   lbipam.cilium.io/ips=192.0.2.81,2001:db8:20:2::81 --overwrite
oc --context "$MGMT" -n "$HCP_NS" get svc router   -o jsonpath='{.spec.ipFamilyPolicy}{" "}{.status.loadBalancer.ingress[*].ip}{"\n"}'
cilium --context "$MGMT" -n cilium bgp routes advertised ipv4 unicast
cilium --context "$MGMT" -n cilium bgp routes advertised ipv6 unicast
oc --context "$MGMT" -n "$HC_NS" get hostedcluster,nodepool
oc --context "$MGMT" -n "$HCP_NS" get network-attachment-definition,vm,vmi,pvc
~~~

If the supported router implementation needs a site adjustment for dual-stack Service allocation, make that adjustment through its supported settings before advancing. Confirm the controller preserves the requested effective label and VIPs. Check the reverse route from the tenant workers across the fabric. The example commands below use the shipped defaults. When editing inputs, use the generated names and the tenant-specific IPv4 and IPv6 values in the API pool. Repeat for the second hosted cluster.

## Guest kubeAPI

Obtain the guest kubeconfig through the approved platform path. Verify context and CA trust, then register the reachable guest endpoint under the exact Argo destination name, for example tenant-a. Use the site's scoped deployment ServiceAccount and permitted namespaces or scoped cluster resources. In the Argo cluster list confirm Connected and verify the child Diff is against that cluster. A registration failure is a stop before guest app enrollment.

~~~bash
GUEST=tenant-a
oc --context "$GUEST" get --raw=/readyz
argocd cluster list
oc --context "$GUEST" get namespace cilium
oc --context "$GUEST" -n cilium get secret cilium-registry-creds -o name
~~~

If necessary, apply the selected guest's cilium Namespace manifest first and create its pull Secret through the site credential workflow. Then enroll tenant-a-clife, followed by tenant-a-cilium. Review both IPv4 and IPv6 Pod and Service address configuration. Enroll tenant-a-bgp once the agent and Enterprise BGP CRDs are ready. Verify sessions and routing for both address families. Then enroll tenant-a-ingress and tenant-a-smoke.

~~~bash
oc --context "$GUEST" -n cilium rollout status deployment/clife-controller-manager --timeout=10m
oc --context "$GUEST" -n cilium rollout status ds/cilium --timeout=15m
oc --context "$GUEST" wait nodes --all --for=condition=Ready --timeout=15m
oc --context "$GUEST" get nodes -o wide
oc --context "$GUEST" get isovalentbgpclusterconfig,isovalentbgppeerconfig,ciliumloadbalancerippool
cilium --context "$GUEST" -n cilium bgp peers
cilium --context "$GUEST" -n cilium bgp routes advertised ipv4 unicast
cilium --context "$GUEST" -n cilium bgp routes advertised ipv6 unicast
oc --context "$GUEST" -n openshift-ingress rollout status deployment/router-default --timeout=10m
oc --context "$GUEST" -n openshift-ingress get svc router-apps-default
oc --context "$GUEST" -n example-smoke rollout status deployment/web --timeout=5m
oc --context "$GUEST" -n example-smoke get endpointslice -l kubernetes.io/service-name=web
oc --context "$GUEST" -n example-smoke get route web -o jsonpath='{.status.ingress[0].conditions[0].status}{"\n"}'
curl --fail --ipv4 --cacert "$SITE_CA" https://web.apps.tenant-a.example.com/
curl --fail --ipv6 --cacert "$SITE_CA" https://web.apps.tenant-a.example.com/
~~~

Verify both advertised VIPs on the intended fabric peers and client HTTP 200 on both routes. If an operator-controlled Deployment needs a restart, diagnose it first and use its supported native rollout action. Preserve the last working SHA and the observed error. Pause new enrollment on failures. Use a reviewed Git revert and explicit sync for version recovery. Assess deletion or pruning separately before touching shared namespaces, storage or credentials.

See [Argo CD private repository configuration](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/) and [manual versus automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

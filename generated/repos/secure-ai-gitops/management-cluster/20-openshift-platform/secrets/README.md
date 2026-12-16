# Site credential inputs

The hosted-cluster namespaces require distinct pull-secret, ssh-key and registry-ca-bundle objects. The guest Cilium namespace requires its own cilium-registry-creds pull Secret. Keep credential material and sealed outputs in the private deployment repository. The [top-level sealed-secrets guide](../../../sealed-secrets/README.md) covers the encrypted path and verification.

Set HC_NS to the intended HostedCluster namespace first. Use the site-approved private files.

~~~bash
oc --context "$MGMT" -n "$HC_NS" create secret generic pull-secret   --type=kubernetes.io/dockerconfigjson --from-file=.dockerconfigjson="$SITE_PULL_SECRET"
oc --context "$MGMT" -n "$HC_NS" create secret generic ssh-key   --from-file=id_rsa.pub="$SITE_WORKER_PUBLIC_KEY"
oc --context "$MGMT" -n "$HC_NS" create configmap registry-ca-bundle   --from-file=ca-bundle.crt="$SITE_REGISTRY_CA"
~~~

Repeat for each hosted namespace with the corresponding private bindings. For ongoing updates, use the site's private secret-management workflow and verify live names and types without printing material.

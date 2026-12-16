# Sealed Secrets in the private deployment repository

Install the upstream Sealed Secrets controller from the vendor chart after mirroring and verifying the package. Use the site's reviewed chart values and OpenShift permissions. The reference Application creates the sample namespace. Add only the resulting encrypted resource to your **private** deployment copy and enroll it there. Bind each file to its exact name, namespace and destination cluster. Retain recovery material under approved encrypted key custody. Management and guest controllers must use different keys.

~~~bash
export SEALED_CHART=/path/to/site-mirror/sealed-secrets-2.17.7.tgz
helm template sealed-secrets "$SEALED_CHART" --namespace sealed-secrets
helm upgrade --install sealed-secrets "$SEALED_CHART" --namespace sealed-secrets --create-namespace --wait
oc -n sealed-secrets get deployment
oc -n example-secrets create secret generic example-config --from-file=config=/private/config.bin --dry-run=client -o yaml |
  kubeseal --cert "$SITE_SEALING_CERT" --scope strict --format yaml > /private/deployment/sealed-secrets/example-config.yaml
oc -n example-secrets get sealedsecret example-config
oc -n example-secrets get secret example-config -o name
~~~

Set the active kube context first or pass the context to each command. Confirm the controller's actual Service and Deployment name before the rollout check. Verify the sealing certificate fingerprint against the intended controller.

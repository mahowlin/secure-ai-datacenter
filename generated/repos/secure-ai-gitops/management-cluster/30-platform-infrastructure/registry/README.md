# Site registry and trust

Mirror the exact vendor catalog, OpenShift release payload, Cilium packages and selected optional component images, and record their digests. Replace the example mirror host and all site-qualified image references before sync. Mirror the selected UBI nginx digest into the guest's approved image source as well.

Merge the registry CA into the management cluster's existing image.config.openshift.io/cluster additionalTrustedCA bundle. Its ConfigMap lives in openshift-config. For a registry with a port, replace the colon with two periods in the ConfigMap key. Review the [IDMS example](../../20-openshift-platform/node-config/image-digest-mirror-set.yaml) and each HostedCluster's imageContentSources. Supply a separate registry-ca-bundle ConfigMap with ca-bundle.crt in each hosted-cluster namespace. Use the site-approved user and entitlement pull Secrets. Check catalog readiness, MachineConfigPool rollout and image pulls without a public fallback.

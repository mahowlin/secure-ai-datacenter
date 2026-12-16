# Install inputs

[The cluster input](../../data/clusters/example-management.yaml) names the management cluster,
chooses the network catalogue, specifies both bonds and declares node IP offsets, serials, MACs,
and stable disk selectors. The renderer derives management host and UCS policy names from that
cluster name. Use the same reviewed hardware records on Compute and Fabric.

[The network catalogue](../../data/networks/example-site.yaml) sets management addressing and
link VLANs. Keep cluster and Service address families aligned with the CNI. [The release input](../../platform-release.yaml)
selects the OpenShift minor, installer release version and site mirror. The collected example
IPv4 ranges are deliberately small and must be replaced with suitably sized site networks.

Use [the installation procedure](../../agents/installation.md) for private credential enrichment
and the qualified Cilium package. The [standalone example](../../examples/standalone/) declares
an independent single-node inventory without hosted-cluster inputs.

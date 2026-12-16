# GitOps component declarations

[Component declarations](gitops/) hold vendor and platform resource shapes whose schema
is stable. The native renderer attaches each component's Kubernetes resources to one
Application unit, binds the site or release values, and emits the seven-band tree.

Network attachments, BGP, DHCP, mirror policy, HostedClusters and NodePools are
constructed from resolved Python inputs. File shapes for Fabric and Compute are
emitted directly in the target format by their own renderers.

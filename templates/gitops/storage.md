# CSI for hosted workers

The [Portworx example](portworx/storage-cluster.yaml) is a swappable CSI implementation. Install the supported Portworx operator and CRDs from the site's mirrored vendor package, select dedicated empty disks by stable ID, and review the StorageCluster and image with the storage owner. The sample assumes at least three eligible storage nodes and separate operator-managed internal metadata. Apply it only after the actual disks and release are bound. The operator publishes px-rwx-block-kubevirt on supported OpenShift Virtualization installations. Verify its StorageProfile provides RWX Block and provision a test claim before enrolling the NodePools.

The DHCP example uses a separate RWO Block lease disk for a single VM. Provide a class that supports that mode. Switch both guest root volumes and the DHCP boot and lease disks to the appropriate classes for a different CSI provider. Migration requires a shared migration-capable mode for every attached disk. The [filesystem StorageClass](portworx/storage-class-filesystem.yaml) illustrates a separate retained PVC policy for ordinary workloads.

~~~bash
oc -n portworx get storagecluster,pods
oc get csidriver pxd.portworx.com
oc get storageclass px-rwx-block-kubevirt
oc get storageprofile px-rwx-block-kubevirt -o yaml
~~~

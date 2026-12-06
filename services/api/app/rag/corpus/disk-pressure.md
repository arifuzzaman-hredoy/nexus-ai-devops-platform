# Runbook: Disk pressure on a node

Service impact: Pods are evicted, writes fail, container images cannot be pulled, and the
kubelet may mark the node as unhealthy.

## Symptoms

- `node_filesystem_avail_bytes` falls below 10% on the root or data volume.
- `DiskPressure` condition is true on the node.
- Image garbage collection or eviction events appear in kubelet logs.
- Logging or database writes fail with `No space left on device`.

## Immediate actions

- Identify the largest consumers with `du -xh --max-depth=2` on the affected mount.
- Delete rotated logs and completed job artifacts that are safe to remove.
- Remove unused container images with the container runtime's prune command.
- Move non-critical workloads off the node if eviction is already happening.
- Expand the volume if the growth is legitimate and the platform supports online expansion.

## Diagnosis

Separate logs, images, and application data. A sudden step change usually means a runaway log
or a backup that was written to the wrong path. Gradual growth suggests missing retention
policies. Check inode usage as well as bytes; inode exhaustion produces similar failures.

## Escalation

Escalate to the platform team if the node is below 5% free space or if pruning would remove
data required for an active incident.

## Verification

Free space is above 20%, the `DiskPressure` condition clears, and evicted workloads are
scheduled and healthy.

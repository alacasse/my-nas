# qBittorrent-Only Deployment Plan

## Executive Summary

**TL;DR:** For a Debian server that should only run qBittorrent, create a minimal Kustomize overlay at `clusters/qbittorrent-only/` that selectively includes only the qBittorrent app from the existing project. This approach reuses your battle-tested VPN + qBittorrent configuration while deploying only what you need, avoiding the overhead of a full NAS stack.

## Goal

Deploy only qBittorrent (with VPN) on a Debian server without the full NAS stack (filebrowser, homepage, portainer, monitoring, etc.).

## Context

The current project is designed as a comprehensive NAS solution with multiple applications:

```
my-nas/
├── apps/
│   ├── base/              # Namespaces (dashboard, management, torrents, observability, nas)
│   ├── nas/               # Filebrowser app
│   ├── networking/        # qBittorrent, homepage, portainer
│   ├── database/          # Database apps
│   └── monitoring/        # Monitoring stack
├── clusters/
│   ├── dev/               # K3s development environment
│   └── prod/              # K3s production environment
└── infrastructure/        # OS install, k3s setup, storage
```

Current cluster overlays ([`clusters/dev/kustomization.yaml`](../clusters/dev/kustomization.yaml) and [`clusters/prod/kustomization.yaml`](../clusters/prod/kustomization.yaml)) include:
- All namespaces from [`apps/base/`](../apps/base/)
- All NAS apps from [`apps/nas/`](../apps/nas/)
- All networking apps from [`apps/networking/`](../apps/networking/) (qBittorrent, homepage, portainer)

## Current qBittorrent Architecture

The qBittorrent app at [`apps/networking/qbittorrent/`](../apps/networking/qbittorrent/) consists of:

### Components

| File | Purpose |
|------|---------|
| [`deployment.yaml`](../apps/networking/qbittorrent/deployment.yaml) | qBittorrent container with VPN (binhex/arch-qbittorrentvpn) |
| [`service.yaml`](../apps/networking/qbittorrent/service.yaml) | Exposes webui (8080) and torrent ports (6881) |
| [`ingress.yaml`](../apps/networking/qbittorrent/ingress.yaml) | Traefik ingress for external access |
| [`configmap.yaml`](../apps/networking/qbittorrent/configmap.yaml) | Default qBittorrent.conf settings |
| [`vpn-configmap.yaml`](../apps/networking/qbittorrent/vpn-configmap.yaml) | OpenVPN configuration template |
| [`pvc.yaml`](../apps/networking/qbittorrent/pvc.yaml) | Storage for config (1Gi) and downloads (100Gi) |
| [`secrets.enc.yaml`](../apps/networking/qbittorrent/secrets.enc.yaml) | VPN credentials (SOPS encrypted) |
| [`scripts/init.sh`](../apps/networking/qbittorrent/scripts/init.sh) | Init container script for config setup |

### Dependencies

1. **Namespace**: `torrents` (defined in [`apps/base/namespaces.yaml`](../apps/base/namespaces.yaml:14))
2. **Storage**: Two PVCs
   - `qbittorrent-config`: 1Gi for application config
   - `nas-downloads`: 100Gi for torrent downloads
3. **VPN**: OpenVPN credentials (optional, can be provided via secret or configmap)
4. **Network**: K3s pod/service networks for LAN access (configured via `LAN_NETWORK` env var)

### Key Configuration

From [`deployment.yaml`](../apps/networking/qbittorrent/deployment.yaml:17-67):

```yaml
image: binhex/arch-qbittorrentvpn
capabilities:
  add: ["NET_ADMIN"]
privileged: true  # Required for VPN tunnel creation

environment:
  - VPN_ENABLED=yes
  - VPN_PROV=custom
  - VPN_CLIENT=openvpn
  - LAN_NETWORK=10.42.0.0/16,10.43.0.0/16  # K3S pod and service networks
  - WEBUI_PORT=8080
  - PUID=1000
  - PGID=1000
  - TZ=America/Montreal
  - QBIT_MEDIA_ROOT=/data
```

## Recommended Solution: Minimal Kustomize Overlay

### Overview

Create a new cluster overlay at `clusters/qbittorrent-only/` that includes only the qBittorrent app and its dependencies.

### Architecture

```
clusters/qbittorrent-only/
├── kustomization.yaml    # Main overlay
├── pv.yaml              # Optional: Static PVs for storage
└── README.md            # Deployment instructions
```

### Implementation

#### 1. Create the Overlay Directory

```bash
mkdir -p clusters/qbittorrent-only
```

#### 2. Create `kustomization.yaml`

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

# qBittorrent-only deployment for Debian server
# Selectively includes only qBittorrent app from the main project

resources:
  # Namespace required by qBittorrent
  - ../../apps/base/namespaces.yaml
  # qBittorrent app with VPN
  - ../../apps/networking/qbittorrent

# Storage configuration for Debian server
# Adjust storageClassName based on your setup:
# - local-path: K3s default (simple, local storage)
# - nfs: Network storage (if you have an NFS server)
# - longhorn: Distributed block storage (if installed)
patches:
  - target:
      kind: PersistentVolumeClaim
      name: qbittorrent-config
    patch: |-
      - op: replace
        path: /spec/storageClassName
        value: local-path  # Change to your storage class
  - target:
      kind: PersistentVolumeClaim
      name: nas-downloads
    patch: |-
      - op: replace
        path: /spec/storageClassName
        value: local-path  # Change to your storage class
```

#### 3. Optional: Create Static PVs

If you need to bind PVCs to specific host paths (e.g., `/data/torrents`), create `pv.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: qbittorrent-config-pv
spec:
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-path
  hostPath:
    path: /var/lib/rancher/k3s/storage/qbittorrent-config
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: nas-downloads-pv
spec:
  capacity:
    storage: 100Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-path
  hostPath:
    path: /data/torrents
```

Then update `kustomization.yaml` to include it:

```yaml
resources:
  - ../../apps/base/namespaces.yaml
  - ../../apps/networking/qbittorrent
  - pv.yaml  # Add this line
```

And patch PVCs to use manual binding:

```yaml
patches:
  - target:
      kind: PersistentVolumeClaim
      name: qbittorrent-config
    patch: |-
      - op: replace
        path: /spec/storageClassName
        value: local-path
      - op: add
        path: /spec/volumeName
        value: qbittorrent-config-pv
  - target:
      kind: PersistentVolumeClaim
      name: nas-downloads
    patch: |-
      - op: replace
        path: /spec/storageClassName
        value: local-path
      - op: add
        path: /spec/volumeName
        value: nas-downloads-pv
```

#### 4. Deploy

```bash
# Validate the overlay
kustomize build clusters/qbittorrent-only

# Apply to cluster
kustomize build clusters/qbittorrent-only | kubectl apply -f -

# Check deployment
kubectl get pods -n torrents
kubectl get pvc -n torrents
```

### Advantages

| Benefit | Explanation |
|---------|-------------|
| **Reuses tested config** | Your VPN + qBittorrent setup is already battle-tested |
| **Single source of truth** | No duplication of configuration |
| **GitOps compatible** | Can use Flux/ArgoCD if desired |
| **Easy to extend** | Add more apps later by including them in the overlay |
| **Minimal overhead** | Only deploys what you need |
| **Consistent with project** | Follows existing patterns and conventions |

### Disadvantages

| Drawback | Mitigation |
|----------|------------|
| K3s overhead | Minimal for a single app (~100MB RAM) |
| Learning curve | Already familiar with Kustomize from this project |

## Alternative Solution: Docker Compose Standalone

### Overview

Extract qBittorrent to a standalone docker-compose project, bypassing Kubernetes entirely.

### Implementation

Create a new repository or directory with:

#### `docker-compose.yml`

```yaml
version: "3.8"

services:
  qbittorrent:
    image: binhex/arch-qbittorrentvpn
    container_name: qbittorrent
    restart: unless-stopped
    cap_add:
      - NET_ADMIN
    privileged: true
    environment:
      - VPN_ENABLED=yes
      - VPN_PROV=custom
      - VPN_CLIENT=openvpn
      - VPN_USER=${VPN_USER}
      - VPN_PASS=${VPN_PASS}
      - LAN_NETWORK=192.168.1.0/24  # Adjust to your LAN
      - NAME_SERVERS=1.1.1.1,8.8.8.8
      - WEBUI_PORT=8080
      - PUID=1000
      - PGID=1000
      - TZ=America/Montreal
      - DEBUG=false
      - QBIT_MEDIA_ROOT=/data
    ports:
      - "8080:8080"  # WebUI
      - "6881:6881"  # Torrent TCP
      - "6881:6881/udp"  # Torrent UDP
    volumes:
      - ./config:/config
      - ./downloads:/data
      - ./vpn-config:/config/openvpn
    networks:
      - qbittorrent-net

networks:
  qbittorrent-net:
    driver: bridge
```

#### `.env`

```bash
VPN_USER=your_vpn_username
VPN_PASS=your_vpn_password
```

#### `vpn-config/custom.ovpn`

Place your OpenVPN configuration file here.

#### Deploy

```bash
# Start
docker-compose up -d

# View logs
docker-compose logs -f qbittorrent

# Stop
docker-compose down
```

### Advantages

| Benefit | Explanation |
|---------|-------------|
| **Simpler** | No Kubernetes overhead |
| **Lightweight** | Only Docker runtime needed |
| **Easy to manage** | Single docker-compose file |
| **Familiar** | Standard Docker Compose workflow |

### Disadvantages

| Drawback | Impact |
|----------|--------|
| **Configuration duplication** | Drift from main project over time |
| **No GitOps** | Manual deployment and updates |
| **Harder to scale** | Adding more apps requires manual setup |
| **Lost investment** | Your Kustomize expertise not utilized |

## Decision Matrix

| Scenario | Recommended Approach |
|----------|---------------------|
| Might add more apps later? | **Minimal Kustomize overlay** |
| Want to use GitOps/Flux? | **Minimal Kustomize overlay** |
| This is a throwaway single-purpose box? | **Docker Compose standalone** |
| Want to reuse tested VPN config? | **Minimal Kustomize overlay** |
| Want minimal resource overhead? | **Docker Compose standalone** |
| Already have K3s installed? | **Minimal Kustomize overlay** |
| Don't want to learn K3s? | **Docker Compose standalone** |

## Implementation Steps (Recommended Solution)

### Step 1: Create Overlay Directory

```bash
mkdir -p clusters/qbittorrent-only
```

### Step 2: Create kustomization.yaml

Copy the recommended `kustomization.yaml` from above, adjusting the `storageClassName` to match your Debian server's setup.

### Step 3: Configure VPN Credentials

Option A: Use SOPS (recommended for production)

```bash
# Create secret
sops --encrypt --kms "arn:aws:kms:..." \
  --encrypted-regex '^(data|stringData)$' \
  apps/networking/qbittorrent/secrets.enc.yaml
```

Option B: Create Kubernetes secret manually

```bash
kubectl create secret generic vpn-credentials \
  --from-literal=VPN_USER=your_username \
  --from-literal=VPN_PASS=your_password \
  -n torrents
```

### Step 4: Configure OpenVPN

Place your `.ovpn` file in [`apps/networking/qbittorrent/vpn-config/`](../apps/networking/qbittorrent/vpn-config/) or update [`vpn-configmap.yaml`](../apps/networking/qbittorrent/vpn-configmap.yaml) with your provider's configuration.

### Step 5: Deploy

```bash
# Validate
kustomize build clusters/qbittorrent-only

# Apply
kustomize build clusters/qbittorrent-only | kubectl apply -f -

# Verify
kubectl get pods -n torrents
kubectl get svc -n torrents
kubectl get ingress -n torrents
```

### Step 6: Access qBittorrent

Access the web UI at:
- Via Ingress: `http://your-server-ip/` (if Traefik is configured)
- Via NodePort: `http://your-server-ip:8080` (if service type is NodePort)

Default credentials (check [`configmap.yaml`](../apps/networking/qbittorrent/configmap.yaml)):
- Username: `admin`
- Password: `adminadmin` (change immediately!)

## Storage Options for Debian Server

### Option 1: local-path (K3s Default)

Simplest option, stores data in `/var/lib/rancher/k3s/storage/`.

**Pros:** No setup required
**Cons:** Not suitable for large datasets, tied to single node

### Option 2: HostPath with Static PVs

Bind PVCs to specific directories on the host.

**Pros:** Full control over storage location
**Cons:** Manual PV management required

### Option 3: NFS

Use an existing NFS server for storage.

**Pros:** Shared storage, can be accessed from multiple nodes
**Cons:** Requires NFS server setup

### Option 4: Longhorn

Distributed block storage for Kubernetes.

**Pros:** Replication, snapshots, easy management
**Cons:** Additional resource overhead (~500MB RAM)

## Troubleshooting

### VPN Not Connecting

```bash
# Check container logs
kubectl logs -n torrents deployment/qbittorrent -f

# Verify VPN credentials
kubectl get secret vpn-credentials -n torrents -o yaml

# Check OpenVPN config
kubectl get configmap vpn-openvpn-config -n torrents -o yaml
```

### Storage Issues

```bash
# Check PVC status
kubectl get pvc -n torrents

# Check PV status
kubectl get pv

# Describe PVC for events
kubectl describe pvc qbittorrent-config -n torrents
```

### Network Issues

```bash
# Check service
kubectl get svc -n torrents

# Check ingress
kubectl get ingress -n torrents

# Test connectivity
kubectl run -it --rm debug --image=busybox --restart=Never -- wget -O- http://qbittorrent:8080
```

## Next Steps

1. **Choose your approach** based on the decision matrix above
2. **Implement the recommended solution** (minimal Kustomize overlay)
3. **Configure VPN credentials** for your provider
4. **Deploy and test** the qBittorrent app
5. **Document any customizations** specific to your Debian server

## References

- [qBittorrent App README](../apps/networking/qbittorrent/README.md)
- [Cluster Admin Guide](../docs/cluster-admin-guide.md)
- [Kustomize Documentation](https://kustomize.io/)
- [binhex/arch-qbittorrentvpn](https://github.com/binhex/documentation)

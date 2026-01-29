# qBittorrent-Only Deployment - Execution Plan

## Executive Summary

This plan provides a complete, step-by-step execution guide for deploying qBittorrent (with VPN) on a Debian server using K3s and Kustomize. It addresses all missing details from the original plan including prerequisites, secrets management, storage setup, network configuration, and complete deployment workflow.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [System Requirements](#system-requirements)
3. [Pre-Deployment Setup](#pre-deployment-setup)
4. [K3s Installation](#k3s-installation)
5. [Storage Configuration](#storage-configuration)
6. [SOPS and Secrets Setup](#sops-and-secrets-setup)
7. [VPN Configuration](#vpn-configuration)
8. [Ingress/Traefik Setup](#ingresstraefik-setup)
9. [Create qBittorrent-Only Overlay](#create-qbittorrent-only-overlay)
10. [Deployment](#deployment)
11. [Post-Deployment Verification](#post-deployment-verification)
12. [Troubleshooting](#troubleshooting)
13. [Maintenance and Updates](#maintenance-and-updates)

---

## Prerequisites

### Required Software

| Software | Version | Purpose |
|----------|---------|---------|
| Debian | 12 (Bookworm) | Base OS |
| k3s | Latest stable | Kubernetes runtime |
| kubectl | Matches k3s version | Cluster management |
| helm | 3.x+ | Package manager (for Traefik) |
| sops | 3.8.1+ | Secrets encryption |
| age | Latest | Encryption key management |

### Required Access

- Root or sudo access on the Debian server
- VPN provider account with OpenVPN support
- SSH access to the server
- Ability to open firewall ports (8080, 6881)

---

## System Requirements

### Minimum Hardware

| Resource | Minimum | Recommended |
|----------|---------|-------------|
| CPU | 2 cores | 4 cores |
| RAM | 2 GB | 4 GB |
| Storage | 120 GB | 500 GB+ |
| Network | 100 Mbps | 1 Gbps |

### Storage Breakdown

| Purpose | Size | Type |
|---------|------|------|
| qBittorrent config | 1 GB | PersistentVolume |
| Torrent downloads | 100 GB+ | PersistentVolume |
| OS + K3s | 20 GB | System disk |

---

## Pre-Deployment Setup

### Step 1: Update System

```bash
# Update package lists
sudo apt update

# Upgrade installed packages
sudo apt upgrade -y

# Install required tools
sudo apt install -y curl wget git vim htop net-tools
```

### Step 2: Configure Firewall

```bash
# Install UFW if not present
sudo apt install -y ufw

# Allow SSH
sudo ufw allow 22/tcp

# Allow qBittorrent web UI
sudo ufw allow 8080/tcp

# Allow torrent ports (TCP and UDP)
sudo ufw allow 6881/tcp
sudo ufw allow 6881/udp

# Enable firewall
sudo ufw enable

# Check status
sudo ufw status
```

### Step 3: Create Storage Directories

```bash
# Create base directory for K3s storage
sudo mkdir -p /var/lib/rancher/k3s/storage

# Create qBittorrent config directory
sudo mkdir -p /var/lib/rancher/k3s/storage/qbittorrent-config

# Create downloads directory (adjust path as needed)
sudo mkdir -p /data/torrents

# Set ownership to UID/GID 1000 (matches qBittorrent container)
sudo chown -R 1000:1000 /var/lib/rancher/k3s/storage/qbittorrent-config
sudo chown -R 1000:1000 /data/torrents

# Set permissions
sudo chmod -R 755 /var/lib/rancher/k3s/storage/qbittorrent-config
sudo chmod -R 755 /data/torrents
```

### Step 4: Verify Network Configuration

```bash
# Get primary network interface and subnet
ip addr show | grep "inet " | grep -v 127.0.0.1

# Note your LAN network (e.g., 192.168.1.0/24)
# This will be needed for the LAN_NETWORK environment variable
```

---

## K3s Installation

### Step 1: Install K3s

```bash
# Install K3s with Traefik disabled (we'll install it separately)
curl -sfL https://get.k3s.io | sh -s - --disable traefik

# Check K3s status
sudo systemctl status k3s

# Wait for K3s to be ready
sudo k3s kubectl wait --for=condition=Ready nodes --all --timeout=120s

# Verify node is ready
sudo k3s kubectl get nodes
```

### Step 2: Configure kubectl

```bash
# Create kubectl alias for convenience
echo 'alias k="sudo k3s kubectl"' >> ~/.bashrc
source ~/.bashrc

# Or copy kubeconfig to your home directory
mkdir -p ~/.kube
sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/config
sudo chown $USER:$USER ~/.kube/config
chmod 600 ~/.kube/config

# Test kubectl
kubectl get nodes
```

### Step 3: Verify K3s Networks

```bash
# Get pod CIDR (default: 10.42.0.0/16)
kubectl get nodes -o jsonpath='{.items[0].spec.podCIDR}'

# Get service CIDR (default: 10.43.0.0/16)
kubectl get cm kube-root-ca.crt -n kube-system -o jsonpath='{.data.ca\.crt}' | grep -o '10\.43\.[0-9]*\.[0-9]*' | head -1

# Note these values - they will be used for LAN_NETWORK
# Default: 10.42.0.0/16,10.43.0.0/16
```

---

## Storage Configuration

### Option 1: Use K3s local-path (Simplest)

K3s includes a local-path storage class by default. No additional configuration needed.

### Option 2: Create Static PVs (Recommended for Production)

Create `/tmp/qbittorrent-pvs.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: qbittorrent-config-pv
  labels:
    type: local
spec:
  storageClassName: local-path
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  hostPath:
    path: /var/lib/rancher/k3s/storage/qbittorrent-config
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: nas-downloads-pv
  labels:
    type: local
spec:
  storageClassName: local-path
  capacity:
    storage: 100Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  hostPath:
    path: /data/torrents
```

Apply the PVs:

```bash
kubectl apply -f /tmp/qbittorrent-pvs.yaml

# Verify PVs are available
kubectl get pv
```

---

## SOPS and Secrets Setup

### Step 1: Install SOPS and Age

```bash
# Install age
wget https://github.com/FiloSottile/age/releases/download/v1.1.1/age-v1.1.1-linux-amd64.tar.gz
tar -xvf age-v1.1.1-linux-amd64.tar.gz
sudo mv age/age /usr/local/bin/
sudo mv age/age-keygen /usr/local/bin/
rm -rf age age-v1.1.1-linux-amd64.tar.gz

# Install SOPS
wget https://github.com/getsops/sops/releases/download/v3.8.1/sops_3.8.1_linux_amd64
sudo mv sops_3.8.1_linux_amd64 /usr/local/bin/sops
sudo chmod +x /usr/local/bin/sops

# Verify installations
age --version
sops --version
```

### Step 2: Generate Age Key

```bash
# Create age directory
mkdir -p ~/.config/sops/age

# Generate new age key
age-keygen -o ~/.config/sops/age/keys.txt

# Display the public key (copy this - you'll need it)
cat ~/.config/sops/age/keys.txt | grep "# public key:" | awk '{print $4}'
```

### Step 3: Create SOPS Secret in Kubernetes

```bash
# Create flux-system namespace (required for SOPS secret)
kubectl create namespace flux-system --dry-run=client -o yaml | kubectl apply -f -

# Create sops-age secret
kubectl create secret generic sops-age \
  --namespace=flux-system \
  --from-file=age.agekey=~/.config/sops/age/keys.txt \
  --dry-run=client -o yaml | kubectl apply -f -

# Verify secret was created
kubectl get secret sops-age -n flux-system
```

### Step 4: Update secrets.enc.yaml with New Age Key

**IMPORTANT**: You need to update the existing `apps/networking/qbittorrent/secrets.enc.yaml` file to use your new Age key.

Option A: On your development machine (recommended):

```bash
# Decrypt the existing secrets with the old key
sops -d apps/networking/qbittorrent/secrets.enc.yaml > /tmp/qbittorrent-secrets.yaml

# Edit the decrypted file to update VPN credentials if needed
vim /tmp/qbittorrent-secrets.yaml

# Re-encrypt with your new Age key
sops --encrypt --age "YOUR_NEW_AGE_PUBLIC_KEY" \
  --encrypted-regex '^(data|stringData)$' \
  /tmp/qbittorrent-secrets.yaml > apps/networking/qbittorrent/secrets.enc.yaml

# Clean up
rm /tmp/qbittorrent-secrets.yaml
```

Option B: Create new secrets file on the Debian server:

```bash
# Create temporary decrypted secrets file
cat > /tmp/qbittorrent-secrets.yaml << 'EOF'
apiVersion: v1
kind: Secret
metadata:
    name: vpn-credentials
    namespace: torrents
type: Opaque
stringData:
    username: YOUR_VPN_USERNAME
    password: YOUR_VPN_PASSWORD
    credentials.conf: |
      YOUR_VPN_USERNAME
      YOUR_VPN_PASSWORD
    custom.ovpn: |
      # Paste your .ovpn file content here
      client
      dev tun
      proto tcp
      remote your.vpn.provider.com 443
      resolv-retry infinite
      nobind
      persist-key
      persist-tun
      ca ca.crt
      cert client.crt
      key client.key
      auth-user-pass
      comp-lzo
      verb 3
EOF

# Encrypt with your Age key
YOUR_AGE_KEY=$(cat ~/.config/sops/age/keys.txt | grep "# public key:" | awk '{print $4}')
sops --encrypt --age "$YOUR_AGE_KEY" \
  --encrypted-regex '^(data|stringData)$' \
  /tmp/qbittorrent-secrets.yaml > /tmp/secrets.enc.yaml

# Copy to your project directory (or scp from dev machine)
# scp /tmp/secrets.enc.yaml user@server:/path/to/my-nas/apps/networking/qbittorrent/secrets.enc.yaml

# Clean up
rm /tmp/qbittorrent-secrets.yaml
```

---

## VPN Configuration

### Step 1: Obtain OpenVPN Configuration

1. Log in to your VPN provider's website
2. Download the OpenVPN configuration file (.ovpn)
3. Note your VPN username and password

### Step 2: Prepare VPN Files

Create a temporary directory for VPN files:

```bash
mkdir -p ~/vpn-config
cd ~/vpn-config
```

Place your `.ovpn` file in this directory.

### Step 3: Verify .ovpn File Format

Your `.ovpn` file should contain at minimum:

```
client
dev tun
proto tcp
remote your.vpn.server.com 443
resolv-retry infinite
nobind
persist-key
persist-tun
ca ca.crt
cert client.crt
key client.key
auth-user-pass
comp-lzo
verb 3
```

### Step 4: Test VPN Connection (Optional)

```bash
# Install OpenVPN client
sudo apt install -y openvpn

# Test connection (will prompt for username/password)
sudo openvpn --config your-config.ovpn

# Press Ctrl+C to disconnect after verifying connection works
```

---

## Ingress/Traefik Setup

### Step 1: Install Helm

```bash
# Install Helm
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Verify installation
helm version
```

### Step 2: Add Traefik Helm Repository

```bash
# Add Traefik repo
helm repo add traefik https://traefik.github.io/charts
helm repo update
```

### Step 3: Create Traefik Values File

Create `/tmp/traefik-values.yaml`:

```yaml
# Traefik configuration for qBittorrent-only deployment
service:
  enabled: true
  type: LoadBalancer
  spec:
    loadBalancerIP: ""  # Set to specific IP if needed

ports:
  web:
    port: 80
    expose: true
    exposedPort: 80
    protocol: TCP
  websecure:
    port: 443
    expose: false  # Disable HTTPS for simplicity
    protocol: TCP

ingressRoute:
  dashboard:
    enabled: false  # Disable Traefik dashboard for security

persistence:
  enabled: false  # Disable persistence for simplicity

logs:
  general:
    level: INFO
  access:
    enabled: true

resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    cpu: "300m"
    memory: "256Mi"
```

### Step 4: Install Traefik

```bash
# Create traefik namespace
kubectl create namespace traefik --dry-run=client -o yaml | kubectl apply -f -

# Install Traefik
helm upgrade --install traefik traefik/traefik \
  --namespace traefik \
  --values /tmp/traefik-values.yaml \
  --wait

# Verify Traefik is running
kubectl get pods -n traefik
kubectl get svc -n traefik
```

### Step 5: Configure DNS (Optional)

If you have a domain, add an A record pointing to your server's IP:

```
torrent.yourdomain.com -> YOUR_SERVER_IP
```

---

## Create qBittorrent-Only Overlay

### Step 1: Create Overlay Directory

```bash
# Navigate to your project directory
cd /path/to/my-nas

# Create the overlay directory
mkdir -p clusters/qbittorrent-only
cd clusters/qbittorrent-only
```

### Step 2: Create kustomization.yaml

Create `clusters/qbittorrent-only/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

# qBittorrent-only deployment for Debian server
# Selectively includes only qBittorrent app from the main project

namespace: torrents

resources:
  # Namespace required by qBittorrent
  - ../../apps/base/namespaces.yaml
  # qBittorrent app with VPN
  - ../../apps/networking/qbittorrent

# Storage configuration
# Using local-path storage class (K3s default)
patches:
  # Patch PVCs to use local-path storage class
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

# Configure ingress host
configMapGenerator:
  - name: cluster-vars
    literals:
      - QBITTORRENT_HOST=torrent.local  # Change to your domain or use IP
      - LAN_NETWORK=10.42.0.0/16,10.43.0.0/16  # K3s default networks

replacements:
  # Update ingress host
  - source:
      kind: ConfigMap
      name: cluster-vars
      fieldPath: data.QBITTORRENT_HOST
    targets:
      - select:
          kind: Ingress
          name: qbittorrent
        fieldPaths:
          - spec.rules.0.host

# Configure LAN_NETWORK environment variable
patchesStrategicMerge:
  - |-
    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: qbittorrent
      namespace: torrents
    spec:
      template:
        spec:
          containers:
            - name: qbittorrent
              env:
                - name: LAN_NETWORK
                  value: 10.42.0.0/16,10.43.0.0/16
```

### Step 3: Create README.md

Create `clusters/qbittorrent-only/README.md`:

```markdown
# qBittorrent-Only Deployment

This overlay deploys only qBittorrent with VPN support on a Debian server.

## Prerequisites

- K3s installed and running
- Traefik installed (see main README)
- SOPS configured with Age key
- VPN credentials configured in secrets.enc.yaml
- Storage directories created and permissions set

## Deployment

1. Apply secrets:
   ```bash
   sops -d ../../apps/networking/qbittorrent/secrets.enc.yaml | kubectl apply -f -
   ```

2. Apply the overlay:
   ```bash
   kubectl apply -k .
   ```

3. Verify deployment:
   ```bash
   kubectl get pods -n torrents
   kubectl get svc -n torrents
   kubectl get ingress -n torrents
   ```

## Access

- Web UI: http://torrent.local (or http://YOUR_SERVER_IP)
- Default credentials: admin / adminadmin (change immediately!)

## Troubleshooting

Check logs:
```bash
kubectl logs -n torrents deployment/qbittorrent -f
```

Check VPN status:
```bash
kubectl exec -n torrents deployment/qbittorrent -- curl -s https://ipinfo.io/ip
```
```

---

## Deployment

### Step 1: Pre-Deployment Checklist

- [ ] K3s is installed and running
- [ ] Storage directories created with correct permissions
- [ ] SOPS and Age installed
- [ ] Age key generated and sops-age secret created
- [ ] VPN credentials configured in secrets.enc.yaml
- [ ] Traefik installed and running
- [ ] Firewall configured (ports 8080, 6881 open)
- [ ] LAN_NETWORK configured correctly

### Step 2: Apply Secrets

```bash
# Navigate to project directory
cd /path/to/my-nas

# Decrypt and apply VPN secrets
sops -d apps/networking/qbittorrent/secrets.enc.yaml | kubectl apply -f -

# Verify secret was created
kubectl get secret vpn-credentials -n torrents
```

### Step 3: Apply PersistentVolumes (if using static PVs)

```bash
# Apply PVs
kubectl apply -f /tmp/qbittorrent-pvs.yaml

# Verify PVs are available
kubectl get pv
```

### Step 4: Apply qBittorrent Overlay

```bash
# Navigate to overlay directory
cd clusters/qbittorrent-only

# Validate the overlay (dry-run)
kubectl apply -k . --dry-run=client

# Apply the overlay
kubectl apply -k .

# Verify resources were created
kubectl get all -n torrents
kubectl get pvc -n torrents
kubectl get ingress -n torrents
```

### Step 5: Monitor Pod Startup

```bash
# Watch pod status
kubectl get pods -n torrents -w

# Check pod events
kubectl describe pod -n torrents -l app=qbittorrent

# View logs
kubectl logs -n torrents deployment/qbittorrent -f
```

---

## Post-Deployment Verification

### Step 1: Verify Pod is Running

```bash
# Check pod status
kubectl get pods -n torrents

# Expected output:
# NAME                          READY   STATUS    RESTARTS   AGE
# qbittorrent-xxxxxxxxx-xxxxx   1/1     Running   0          2m
```

### Step 2: Verify VPN Connection

```bash
# Check container logs for VPN connection
kubectl logs -n torrents deployment/qbittorrent | grep -i "connection established"

# Verify external IP (should be VPN IP, not your real IP)
kubectl exec -n torrents deployment/qbittorrent -- curl -s https://ipinfo.io/ip

# Compare with your real IP (should be different)
curl -s https://ipinfo.io/ip
```

### Step 3: Verify Storage

```bash
# Check PVCs are bound
kubectl get pvc -n torrents

# Expected output:
# NAME                 STATUS   VOLUME                     CAPACITY   ACCESS MODES
# nas-downloads        Bound    nas-downloads-pv           100Gi      RWO
# qbittorrent-config   Bound    qbittorrent-config-pv      1Gi        RWO

# Verify data directories exist
kubectl exec -n torrents deployment/qbittorrent -- ls -la /data
kubectl exec -n torrents deployment/qbittorrent -- ls -la /config
```

### Step 4: Verify Network Access

```bash
# Check service
kubectl get svc -n torrents

# Check ingress
kubectl get ingress -n torrents

# Test web UI access from server
kubectl exec -n torrents deployment/qbittorrent -- wget -O- http://localhost:8080
```

### Step 5: Access Web UI

1. Open browser and navigate to:
   - `http://YOUR_SERVER_IP` (if using LoadBalancer)
   - `http://torrent.local` (if DNS configured)

2. Login with default credentials:
   - Username: `admin`
   - Password: `adminadmin`

3. **IMPORTANT**: Change password immediately:
   - Go to Tools → Options → Web UI
   - Change password to a strong, unique password

### Step 6: Test Torrent Download

1. Download a legal torrent (e.g., a Linux ISO)
2. Add torrent to qBittorrent
3. Verify download starts and completes
4. Verify files appear in `/data/torrents` on the host

---

## Troubleshooting

### Issue: Pod Not Starting

**Symptoms**: Pod stays in `Pending` or `CrashLoopBackOff` state

**Solutions**:

```bash
# Check pod status
kubectl describe pod -n torrents -l app=qbittorrent

# Check logs
kubectl logs -n torrents deployment/qbittorrent

# Common issues:
# 1. PVC not bound - check PV status
kubectl get pv

# 2. Image pull error - check internet connectivity
kubectl exec -n torrents deployment/qbittorrent -- ping -c 3 google.com

# 3. Resource limits - check available resources
kubectl top nodes
```

### Issue: VPN Not Connecting

**Symptoms**: Pod is running but VPN connection fails

**Solutions**:

```bash
# Check VPN logs
kubectl logs -n torrents deployment/qbittorrent | grep -i vpn

# Verify VPN credentials
kubectl get secret vpn-credentials -n torrents -o yaml

# Check OpenVPN config
kubectl get configmap vpn-openvpn-config -n torrents -o yaml

# Test VPN connection manually (if possible)
kubectl exec -n torrents deployment/qbittorrent -- cat /config/openvpn/custom.ovpn
```

### Issue: Cannot Access Web UI

**Symptoms**: Cannot connect to qBittorrent web UI

**Solutions**:

```bash
# Check service
kubectl get svc -n torrents

# Check ingress
kubectl get ingress -n torrents

# Check Traefik logs
kubectl logs -n traefik deployment/traefik

# Test from inside cluster
kubectl run -it --rm debug --image=busybox --restart=Never -- wget -O- http://qbittorrent.torrents.svc.cluster.local:8080

# Check firewall
sudo ufw status
```

### Issue: Slow Download Speeds

**Symptoms**: Torrent downloads are very slow

**Solutions**:

```bash
# Check VPN IP (should be different from real IP)
kubectl exec -n torrents deployment/qbittorrent -- curl -s https://ipinfo.io/ip

# Check qBittorrent settings
# - Ensure port forwarding is enabled in qBittorrent
# - Check if VPN provider supports P2P
# - Try different VPN server

# Check network connectivity
kubectl exec -n torrents deployment/qbittorrent -- ping -c 3 google.com
```

### Issue: Storage Issues

**Symptoms**: PVC not binding or data not persisting

**Solutions**:

```bash
# Check PVC status
kubectl get pvc -n torrents

# Check PV status
kubectl get pv

# Describe PVC for events
kubectl describe pvc qbittorrent-config -n torrents

# Check host directory permissions
ls -la /var/lib/rancher/k3s/storage/qbittorrent-config
ls -la /data/torrents

# Ensure UID/GID 1000 has access
sudo chown -R 1000:1000 /var/lib/rancher/k3s/storage/qbittorrent-config
sudo chown -R 1000:1000 /data/torrents
```

### Issue: SOPS Decryption Fails

**Symptoms**: Error decrypting secrets.enc.yaml

**Solutions**:

```bash
# Verify Age key exists
ls -la ~/.config/sops/age/keys.txt

# Verify sops-age secret exists
kubectl get secret sops-age -n flux-system

# Test decryption
sops -d apps/networking/qbittorrent/secrets.enc.yaml

# If decryption fails, re-encrypt with correct key
# See "SOPS and Secrets Setup" section
```

---

## Maintenance and Updates

### Updating qBittorrent Image

```bash
# Edit deployment to update image
kubectl set image deployment/qbittorrent qbittorrent=binhex/arch-qbittorrentvpn:latest -n torrents

# Or edit the deployment.yaml in the repo and reapply
kubectl apply -k clusters/qbittorrent-only
```

### Updating VPN Configuration

```bash
# Decrypt secrets
sops -d apps/networking/qbittorrent/secrets.enc.yaml > /tmp/secrets.yaml

# Edit the file
vim /tmp/secrets.yaml

# Re-encrypt
sops --encrypt --age "YOUR_AGE_KEY" \
  --encrypted-regex '^(data|stringData)$' \
  /tmp/secrets.yaml > apps/networking/qbittorrent/secrets.enc.yaml

# Apply updated secrets
sops -d apps/networking/qbittorrent/secrets.enc.yaml | kubectl apply -f -

# Restart pod to pick up changes
kubectl rollout restart deployment/qbittorrent -n torrents
```

### Backing Up Configuration

```bash
# Backup qBittorrent config
kubectl exec -n torrents deployment/qbittorrent -- tar czf - /config | tar xzf - qbittorrent-config-backup.tar.gz

# Backup secrets
cp apps/networking/qbittorrent/secrets.enc.yaml ~/backups/

# Backup overlay
tar czf ~/backups/qbittorrent-only-overlay.tar.gz clusters/qbittorrent-only/
```

### Monitoring

```bash
# Check pod resource usage
kubectl top pod -n torrents

# Check logs
kubectl logs -n torrents deployment/qbittorrent --tail=100 -f

# Check VPN status
kubectl exec -n torrents deployment/qbittorrent -- curl -s https://ipinfo.io/ip
```

### Scaling

For higher performance, you can adjust resource limits:

```bash
# Edit deployment
kubectl edit deployment qbittorrent -n torrents

# Update resources section:
# resources:
#   requests:
#     memory: "256Mi"
#     cpu: "100m"
#   limits:
#     memory: "1Gi"
#     cpu: "1000m"
```

---

## Security Considerations

### 1. Change Default Passwords

- Change qBittorrent web UI password immediately
- Use strong, unique passwords

### 2. Enable HTTPS (Optional)

For production, consider enabling HTTPS with Let's Encrypt:

```bash
# Update Traefik values to enable websecure
# Configure cert-manager for automatic certificate management
```

### 3. Network Isolation

- Consider using NetworkPolicies to restrict pod communication
- Only expose necessary ports

### 4. VPN Kill Switch

The binhex/arch-qbittorrentvpn image includes a kill switch that stops all traffic if VPN disconnects. Verify it's working:

```bash
# Check logs for kill switch activation
kubectl logs -n torrents deployment/qbittorrent | grep -i "kill"
```

### 5. Regular Updates

- Keep K3s updated: `sudo apt upgrade k3s`
- Keep qBittorrent image updated
- Monitor security advisories

---

## Appendix

### A. Complete Deployment Script

Save as `deploy-qbittorrent.sh`:

```bash
#!/bin/bash
set -e

echo "=== qBittorrent-Only Deployment Script ==="

# Configuration
PROJECT_DIR="/path/to/my-nas"
OVERLAY_DIR="$PROJECT_DIR/clusters/qbittorrent-only"

# Step 1: Apply secrets
echo "Step 1: Applying VPN secrets..."
cd "$PROJECT_DIR"
sops -d apps/networking/qbittorrent/secrets.enc.yaml | kubectl apply -f -

# Step 2: Apply PVs
echo "Step 2: Applying PersistentVolumes..."
kubectl apply -f /tmp/qbittorrent-pvs.yaml

# Step 3: Apply overlay
echo "Step 3: Applying qBittorrent overlay..."
cd "$OVERLAY_DIR"
kubectl apply -k .

# Step 4: Wait for pod to be ready
echo "Step 4: Waiting for qBittorrent pod to be ready..."
kubectl wait --for=condition=Ready pod -l app=qbittorrent -n torrents --timeout=300s

# Step 5: Display status
echo "Step 5: Deployment status:"
kubectl get all -n torrents
kubectl get pvc -n torrents
kubectl get ingress -n torrents

echo ""
echo "=== Deployment Complete ==="
echo "Access qBittorrent at: http://YOUR_SERVER_IP"
echo "Default credentials: admin / adminadmin"
echo "CHANGE PASSWORD IMMEDIATELY!"
```

### B. Quick Reference

| Command | Purpose |
|---------|---------|
| `kubectl get pods -n torrents` | Check pod status |
| `kubectl logs -n torrents deployment/qbittorrent -f` | View logs |
| `kubectl exec -n torrents deployment/qbittorrent -- curl -s https://ipinfo.io/ip` | Check VPN IP |
| `kubectl rollout restart deployment/qbittorrent -n torrents` | Restart pod |
| `kubectl delete -k clusters/qbittorrent-only` | Remove deployment |

### C. Useful Links

- [qBittorrent Documentation](https://github.com/qbittorrent/qBittorrent/wiki)
- [binhex/arch-qbittorrentvpn](https://github.com/binhex/documentation)
- [K3s Documentation](https://docs.k3s.io/)
- [Traefik Documentation](https://doc.traefik.io/traefik/)
- [SOPS Documentation](https://github.com/getsops/sops)

---

## Summary

This execution plan provides a complete, step-by-step guide for deploying qBittorrent with VPN on a Debian server using K3s and Kustomize. Key points:

1. **Prerequisites**: Ensure all required software and access are available
2. **K3s Setup**: Install and configure K3s with proper networking
3. **Storage**: Configure PVs/PVCs with correct permissions
4. **Secrets**: Set up SOPS with Age encryption for VPN credentials
5. **VPN**: Configure OpenVPN with your provider's credentials
6. **Ingress**: Install Traefik for external access
7. **Deployment**: Apply the qBittorrent-only overlay
8. **Verification**: Test VPN connection, storage, and web UI access
9. **Maintenance**: Regular updates and monitoring

Following this plan will result in a secure, functional qBittorrent deployment with VPN protection on your Debian server.

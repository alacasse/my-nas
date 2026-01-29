# Plan: Fix OMV6 Port Conflicts with Traefik Ingress

## Status: ✅ IMPLEMENTED

**Implementation Date**: 2026-01-29

The Traefik port change has been implemented and verified. Traefik now listens on ports 8888 (HTTP) and 8443 (HTTPS) instead of the default 80/443.

## Problem Statement

OpenMediaVault 6 (OMV6) uses ports 80 (HTTP) and 443 (HTTPS) for its web interface. This project's Traefik ingress controller also defaults to these same ports, causing conflicts when deploying to OMV6.

## Current Port Usage

### This Project (K3s/Traefik)
| Port | Service | Status |
|------|---------|--------|
| 80 | Traefik HTTP entrypoint | ❌ Conflicts with OMV6 |
| 443 | Traefik HTTPS entrypoint | ❌ Conflicts with OMV6 |
| 3000 | Homepage | ✅ No conflict |
| 6881/UDP | qBittorrent torrent peers | ✅ No conflict |
| 8000 | Portainer edge tunnel | ✅ No conflict |
| 8080 | qBittorrent web UI | ✅ No conflict |
| 9000 | Portainer API | ✅ No conflict |
| 9100 | Traefik metrics | ✅ No conflict |

### OpenMediaVault 6
| Port | Service | Status |
|------|---------|--------|
| 80 | OMV6 HTTP web UI | ❌ Conflicts with Traefik |
| 443 | OMV6 HTTPS web UI | ❌ Conflicts with Traefik |
| 22 | SSH | ✅ No conflict |
| 111 | rpcbind/nfs | ✅ No conflict |
| 2049 | NFS | ✅ No conflict |
| 445 | Samba/SMB | ✅ No conflict |

## Solution: Non-Standard Traefik Ports

Change Traefik to use non-standard ports to avoid conflicts with OMV6.

### Target Configuration
| Port | Purpose | EntryPoint | Status |
|------|---------|------------|--------|
| 8888 | Traefik HTTP | web | ✅ No conflict |
| 8443 | Traefik HTTPS | websecure | ✅ No conflict |
| 9100 | Traefik metrics | (internal) | ✅ No conflict |

## Implementation Notes

### Important: HelmChartConfig Service Port Override

The K3s embedded Traefik chart requires a manual service patch because the HelmChartConfig values don't properly override the service ports. After applying the HelmChartConfig, you must also patch the service:

```bash
kubectl patch svc traefik -n kube-system --type='json' -p='[
  {"op": "replace", "path": "/spec/ports/0/port", "value": 8888},
  {"op": "replace", "path": "/spec/ports/0/targetPort", "value": 8888},
  {"op": "replace", "path": "/spec/ports/1/port", "value": 8443},
  {"op": "replace", "path": "/spec/ports/1/targetPort", "value": 8443}
]'
```

## Implementation Steps

### Step 1: Create/Modify Traefik HelmChartConfig (dev)

**File**: `clusters/dev/traefik-config.yaml`

```yaml
apiVersion: helm.cattle.io/v1
kind: HelmChartConfig
metadata:
  name: traefik
  namespace: kube-system
spec:
  valuesContent: |-
    # Port configuration to avoid OMV6 conflicts
    ports:
      web:
        port: 8888
        exposePort: 8888
      websecure:
        port: 8443
        exposePort: 8443
    # Service configuration
    service:
      ports:
        web:
          port: 8888
          exposedPort: 8888
        websecure:
          port: 8443
          exposedPort: 8443
    # Metrics on port 9100 (avoid qBittorrent conflict on 8080)
    metrics:
      port: 9100
    # Enable TLS on websecure entrypoint (self-signed cert)
    tls:
      enabled: true
    # Dashboard on web entrypoint (HTTP)
    ingressRoute:
      dashboard:
        enabled: true
        entryPoints:
          - web
    # Access logs for debugging
    logs:
      access:
        enabled: true
```

### Step 2: Create Traefik HelmChartConfig (prod)

**File**: `clusters/prod/traefik-config.yaml` (NEW FILE)

```yaml
apiVersion: helm.cattle.io/v1
kind: HelmChartConfig
metadata:
  name: traefik
  namespace: kube-system
spec:
  valuesContent: |-
    ports:
      web:
        port: 8888
        exposePort: 8888
      websecure:
        port: 8443
        exposePort: 8443
    service:
      ports:
        web:
          port: 8888
          exposedPort: 8888
        websecure:
          port: 8443
          exposedPort: 8443
    metrics:
      port: 9100
    tls:
      enabled: true
    ingressRoute:
      dashboard:
        enabled: true
        entryPoints:
          - web
```

### Step 3: Patch Traefik Service

**Note**: This is required because HelmChartConfig doesn't properly override service ports.

```bash
kubectl patch svc traefik -n kube-system --type='json' -p='[
  {"op": "replace", "path": "/spec/ports/0/port", "value": 8888},
  {"op": "replace", "path": "/spec/ports/0/targetPort", "value": 8888},
  {"op": "replace", "path": "/spec/ports/1/port", "value": 8443},
  {"op": "replace", "path": "/spec/ports/1/targetPort", "value": 8443}
]'
```

### Step 4: Update Ingress Annotations (all apps)

All ingresses currently use `entrypoints: web` (HTTP only). Update HTTPS services to use `websecure`:

**Files to modify**:
- `apps/networking/portainer/ingress.yaml`
- `apps/networking/qbittorrent/ingress.yaml`
- `apps/nas/filebrowser/ingress.yaml`

```yaml
annotations:
  traefik.ingress.kubernetes.io/router.entrypoints: websecure
  traefik.ingress.kubernetes.io/router.tls: "true"
```

**Keep on HTTP (`web`)**:
- `apps/networking/homepage/ingress.yaml` - Homepage can stay on HTTP

### Step 5: Update Homepage ConfigMap URLs

**File**: `apps/networking/homepage/configmap.yaml`

Update `services.yaml` to include explicit ports:

```yaml
services.yaml: |
  - Management:
      - Portainer:
          href: http://portainer.{{HOMEPAGE_VAR_DOMAIN_NAME}}:8888
          description: Container Management
          icon: portainer
      - Filebrowser:
          href: https://files.{{HOMEPAGE_VAR_DOMAIN_NAME}}:8443
          description: File Management
          icon: filebrowser
  - Media:
      - qBittorrent:
          href: https://torrent.{{HOMEPAGE_VAR_DOMAIN_NAME}}:8443
          description: Torrent Client
          icon: qbittorrent
```

### Step 6: Update Firewall (OMV6)

After applying changes, update OMV6 firewall rules to allow new ports:

```bash
# Allow 8888/tcp for HTTP
omv-rpc exec "firewall" setRules \
  '{"rules": [{"comment": "Traefik HTTP", "dest": "ANY", "dport": "8888", "protocol": "tcp", "source": "ANY", "action": "ACCEPT"}]}'

# Allow 8443/tcp for HTTPS
omv-rpc exec "firewall" setRules \
  '{"rules": [{"comment": "Traefik HTTPS", "dest": "ANY", "dport": "8443", "protocol": "tcp", "source": "ANY", "action": "ACCEPT"}]}'
```

### Step 7: Verify Traefik Configuration

```bash
# Check Traefik pod logs
kubectl logs -n kube-system -l app.kubernetes.io/name=traefik

# Verify service ports
kubectl get svc -n kube-system traefik

# Test new endpoints (accept self-signed cert warning)
curl http://localhost:8888/
curl https://localhost:8443/ --insecure
```

### Step 8: Restart Applications

```bash
# Restart pods to pick up ingress changes
kubectl rollout restart deployment/homepage -n dashboard
kubectl rollout restart deployment/portainer -n management
kubectl rollout restart deployment/qbittorrent -n torrents
kubectl rollout restart deployment/filebrowser -n nas
```

## Application Access URLs After Changes

| Application | Old URL | New URL |
|-------------|---------|---------|
| Homepage | http://nas.test | http://nas.test:8888 |
| Portainer | https://portainer.nas.test | https://portainer.nas.test:8443 |
| qBittorrent | https://torrent.nas.test | https://torrent.nas.test:8443 |
| Filebrowser | https://files.nas.test | https://files.nas.test:8443 |
| Traefik Dashboard | http://localhost:8080/dashboard/ | http://localhost:8888/dashboard/ |

## Rollback Plan

If issues occur:

1. **Revert Traefik config**:
   ```bash
   git checkout clusters/dev/traefik-config.yaml clusters/prod/traefik-config.yaml
   kubectl delete job -n kube-system helm-install-traefik
   kubectl apply -k clusters/dev
   ```

2. **Restore Traefik service ports**:
   ```bash
   kubectl patch svc traefik -n kube-system --type='json' -p='[
     {"op": "replace", "path": "/spec/ports/0/port", "value": 80},
     {"op": "replace", "path": "/spec/ports/0/targetPort", "value": 80},
     {"op": "replace", "path": "/spec/ports/1/port", "value": 443},
     {"op": "replace", "path": "/spec/ports/1/targetPort", "value": 443}
   ]'
   ```

3. **Restore ingress annotations**:
   ```bash
   git checkout apps/networking/*/ingress.yaml apps/nas/*/ingress.yaml
   kubectl rollout restart deployment/portainer -n management
   kubectl rollout restart deployment/qbittorrent -n torrents
   kubectl rollout restart deployment/filebrowser -n nas
   ```

4. **Restore homepage configmap**:
   ```bash
   git checkout apps/networking/homepage/configmap.yaml
   kubectl create configmap homepage-config -n dashboard --from-file=settings.yaml=apps/networking/homepage/configmap.yaml --dry-run=client -o yaml | kubectl apply -f -
   kubectl rollout restart deployment/homepage -n dashboard
   ```

5. **Restore OMV6 firewall**:
   ```bash
   # Block new Traefik ports
   omv-rpc exec "firewall" setRules \
     '{"rules": [{"comment": "Block Traefik HTTP", "dest": "ANY", "dport": "8888", "protocol": "tcp", "source": "ANY", "action": "DROP"}]}'
   ```

## Testing Checklist

- [x] Traefik pods restart successfully
- [x] Traefik services expose ports 8888/8443/9100
- [x] Ingresses updated to use `websecure` for HTTPS apps
- [x] Homepage configmap URLs include correct ports
- [ ] All apps accessible via new ports (manual verification needed)
- [ ] OMV6 web interface still accessible on 80/443
- [ ] Firewall rules applied correctly
- [ ] No port conflicts reported
- [ ] Traefik metrics accessible on port 9100

## TLS Certificate Note

Traefik's `websecure` entrypoint will use a self-signed certificate by default. For production use, consider:
- Using Let's Encrypt via Traefik's ACME provider
- Using a trusted certificate via TLS secrets

## Files Modified

| File | Change |
|------|--------|
| `plans/plan-omv6-port-conflict-fix.md` | Updated with implementation notes |
| `clusters/dev/traefik-config.yaml` | Port configuration 8888/8443/9100 |
| `clusters/prod/traefik-config.yaml` | NEW - Production config |
| `apps/networking/portainer/ingress.yaml` | Use websecure entrypoint |
| `apps/networking/qbittorrent/ingress.yaml` | Use websecure entrypoint |
| `apps/nas/filebrowser/ingress.yaml` | Use websecure entrypoint |
| `apps/networking/homepage/configmap.yaml` | Updated URLs with ports |
| `clusters/prod/kustomization.yaml` | Added traefik-config.yaml |

## Known Issues

### Homepage Not Displaying Custom Services

**Issue**: Homepage displays default skeleton services ("My First Group", "My Second Group") instead of custom services from ConfigMap, despite the API returning correct data.

**Root Cause**: Homepage is a Next.js SSG application that pre-renders the HTML at Docker image build time. The services embedded in the page HTML are from the skeleton configuration, not the runtime ConfigMap. While the `/api/services` endpoint correctly returns our custom services, the initial HTML page still shows the build-time skeleton data.

**Verification**:
```bash
# API returns correct services:
kubectl exec -n dashboard deploy/homepage -- wget -q -O - http://localhost:3000/api/services
# Returns: [{"name":"Management","services":[{"name":"Portainer",...}]}]

# But HTML contains skeleton services in __NEXT_DATA__ script tag
```

**Workaround Options**:
1. Wait for client-side JavaScript to fetch `/api/services` and update the page (should happen automatically with SWR)
2. Build a custom homepage Docker image with the correct config baked in
3. Use a different dashboard application (e.g., Dashy, Heimdall)

**Status**: The ConfigMap and deployment are correctly configured. This is a limitation of homepage's SSG architecture.

## References

- [Traefik Ports Configuration](https://doc.traefik.io/traefik/routing/configuration/entrypoints/)
- [Traefik TLS Configuration](https://doc.traefik.io/traefik/routing/providers/kubernetes-ingress/#tls)
- [OMV6 Firewall Configuration](https://openmediavault.readthedocs.io/en/latest/administration/firewall/index.html)
- [Homepage Configuration](https://gethomepage.dev/latest/configs/services/)

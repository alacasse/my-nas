# Kustomize ConfigMap Best Practices

## Overview

This document explains the ConfigMap issues encountered with the FileBrowser deployment and provides best practices and scripting solutions to prevent similar issues in the future.

## The Problem

When using Kustomize's `configMapGenerator`, several issues can cause pods to fail to find their ConfigMaps:

### Issue 1: Hash Suffix Mismatch
Kustomize generates ConfigMaps with hash suffixes (e.g., `my-config-abc123`) for immutable infrastructure. However, the name transformer that updates references in deployments can fail, leaving pods looking for `my-config` while the actual ConfigMap is named `my-config-abc123`.

### Issue 2: Namespace Mismatch  
Without an explicit `namespace` field in `kustomization.yaml`, generated ConfigMaps may be created in the `default` namespace instead of the target namespace, making them inaccessible to pods in other namespaces.

### Issue 3: Manual Creation Bypasses GitOps
Manually creating ConfigMaps with `kubectl create configmap` works temporarily but:
- Breaks infrastructure-as-code practices
- Isn't tracked in version control
- Doesn't integrate with GitOps workflows
- Requires manual updates for every change

## The Solution

### 1. Kustomization Configuration

Always include both `namespace` and `disableNameSuffixHash` in your kustomization.yaml:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: nas  # Ensures all resources go to correct namespace

resources:
  - deployment.yaml
  - service.yaml
  # ... other resources

configMapGenerator:
  - name: my-scripts
    files:
      - scripts/init.sh
      - scripts/setup.sh
    options:
      disableNameSuffixHash: true  # Ensures consistent naming
```

**Why disable hash suffix?**
- Simplifies ConfigMap references (no name transformer dependency)
- Works reliably across different Kustomize versions
- Makes debugging easier (name is predictable)

**Trade-off:**
- ConfigMap changes require manual pod restarts
- Loses automatic rolling updates on ConfigMap content changes

### 2. Deployment Reference

In your deployment, always reference the base ConfigMap name (never include a hash):

```yaml
volumes:
  - name: scripts
    configMap:
      name: my-scripts  # Base name only, no hash!
      defaultMode: 0755
```

### 3. Verify Before Applying

Always test your Kustomize build before applying:

```bash
# Build and inspect
kubectl kustomize apps/nas/filebrowser/ > /tmp/manifests.yaml
cat /tmp/manifests.yaml

# Verify ConfigMap name matches deployment reference
kubectl kustomize apps/nas/filebrowser/ | grep -A 5 "kind: ConfigMap"
kubectl kustomize apps/nas/filebrowser/ | grep -A 3 "configMap:"

# Dry-run apply
kubectl apply -k apps/nas/filebrowser/ --dry-run=client
```

## Scripting Solutions

### Script 1: Validate ConfigMap References

Create `scripts/validate-configmap-refs.sh`:

```bash
#!/bin/bash
set -euo pipefail

# Validates that ConfigMap references in deployments match generated ConfigMaps

APP_PATH="${1:-apps/nas/filebrowser}"

echo "Validating ConfigMap references in ${APP_PATH}..."

# Build manifests
MANIFESTS=$(kubectl kustomize "${APP_PATH}")

# Extract ConfigMap names
CONFIGMAPS=$(echo "${MANIFESTS}" | yq eval 'select(.kind == "ConfigMap") | .metadata.name' -)

# Extract ConfigMap references from volumes
REFERENCES=$(echo "${MANIFESTS}" | yq eval '
  select(.kind == "Deployment") |
  .spec.template.spec.volumes[]? |
  select(.configMap != null) |
  .configMap.name
' -)

echo "Generated ConfigMaps:"
echo "${CONFIGMAPS}"
echo ""
echo "Deployment References:"
echo "${REFERENCES}"
echo ""

# Check for mismatches
MISMATCHES=0
while IFS= read -r ref; do
  if ! echo "${CONFIGMAPS}" | grep -q "^${ref}$"; then
    echo "❌ ERROR: Deployment references ConfigMap '${ref}' but it doesn't exist!"
    MISMATCHES=$((MISMATCHES + 1))
  else
    echo "✅ ConfigMap '${ref}' reference is valid"
  fi
done <<< "${REFERENCES}"

if [ ${MISMATCHES} -gt 0 ]; then
  echo ""
  echo "❌ Found ${MISMATCHES} ConfigMap reference mismatch(es)"
  exit 1
fi

echo ""
echo "✅ All ConfigMap references are valid"
```

Usage:
```bash
chmod +x scripts/validate-configmap-refs.sh
./scripts/validate-configmap-refs.sh apps/nas/filebrowser
```

### Script 2: Restart Pods After ConfigMap Update

Create `scripts/restart-configmap-pods.sh`:

```bash
#!/bin/bash
set -euo pipefail

# Restarts pods that use a specific ConfigMap after it's been updated

NAMESPACE="${1:?Namespace required}"
CONFIGMAP_NAME="${2:?ConfigMap name required}"

echo "Finding pods that use ConfigMap '${CONFIGMAP_NAME}' in namespace '${NAMESPACE}'..."

# Find deployments that reference this ConfigMap
DEPLOYMENTS=$(kubectl get deployments -n "${NAMESPACE}" -o json | \
  jq -r --arg cm "${CONFIGMAP_NAME}" '
    .items[] |
    select(
      .spec.template.spec.volumes[]?.configMap.name == $cm
    ) |
    .metadata.name
  ')

if [ -z "${DEPLOYMENTS}" ]; then
  echo "No deployments found using ConfigMap '${CONFIGMAP_NAME}'"
  exit 0
fi

echo "Found deployments: ${DEPLOYMENTS}"
echo ""

for deployment in ${DEPLOYMENTS}; do
  echo "Restarting deployment: ${deployment}"
  kubectl rollout restart deployment "${deployment}" -n "${NAMESPACE}"
  
  echo "Waiting for rollout to complete..."
  kubectl rollout status deployment "${deployment}" -n "${NAMESPACE}" --timeout=60s
  echo "✅ ${deployment} restarted successfully"
  echo ""
done

echo "✅ All deployments restarted successfully"
```

Usage:
```bash
chmod +x scripts/restart-configmap-pods.sh

# Update ConfigMap
kubectl apply -k apps/nas/filebrowser/

# Restart affected pods
./scripts/restart-configmap-pods.sh nas filebrowser-scripts
```

### Script 3: Deploy with ConfigMap Update

Create `scripts/deploy-with-configmap-restart.sh`:

```bash
#!/bin/bash
set -euo pipefail

# Deploys an app and restarts pods if ConfigMap was updated

APP_PATH="${1:?App path required (e.g., apps/nas/filebrowser)}"
NAMESPACE="${2:-nas}"

echo "Deploying ${APP_PATH} to namespace ${NAMESPACE}..."

# Extract ConfigMap names from the app
CONFIGMAPS=$(kubectl kustomize "${APP_PATH}" | \
  yq eval 'select(.kind == "ConfigMap") | .metadata.name' -)

if [ -z "${CONFIGMAPS}" ]; then
  echo "No ConfigMaps found in ${APP_PATH}"
  kubectl apply -k "${APP_PATH}"
  exit 0
fi

echo "ConfigMaps to watch: ${CONFIGMAPS}"

# Check if ConfigMaps exist and capture their resource versions
declare -A OLD_VERSIONS
for cm in ${CONFIGMAPS}; do
  if kubectl get configmap "${cm}" -n "${NAMESPACE}" &>/dev/null; then
    OLD_VERSIONS["${cm}"]=$(kubectl get configmap "${cm}" -n "${NAMESPACE}" -o jsonpath='{.metadata.resourceVersion}')
    echo "ConfigMap '${cm}' current version: ${OLD_VERSIONS["${cm}"]}"
  else
    echo "ConfigMap '${cm}' doesn't exist yet"
  fi
done

# Apply manifests
echo ""
echo "Applying manifests..."
kubectl apply -k "${APP_PATH}"

# Check if any ConfigMap was updated
UPDATED_CONFIGMAPS=""
for cm in ${CONFIGMAPS}; do
  NEW_VERSION=$(kubectl get configmap "${cm}" -n "${NAMESPACE}" -o jsonpath='{.metadata.resourceVersion}')
  if [ "${OLD_VERSIONS["${cm}"]:-}" != "${NEW_VERSION}" ]; then
    echo "ConfigMap '${cm}' was updated (${OLD_VERSIONS["${cm}"]:-new} -> ${NEW_VERSION})"
    UPDATED_CONFIGMAPS="${UPDATED_CONFIGMAPS} ${cm}"
  fi
done

if [ -n "${UPDATED_CONFIGMAPS}" ]; then
  echo ""
  echo "ConfigMaps were updated, restarting affected pods..."
  for cm in ${UPDATED_CONFIGMAPS}; do
    ./scripts/restart-configmap-pods.sh "${NAMESPACE}" "${cm}"
  done
else
  echo ""
  echo "No ConfigMaps were updated, no pod restarts needed"
fi

echo ""
echo "✅ Deployment complete"
```

Usage:
```bash
chmod +x scripts/deploy-with-configmap-restart.sh

# Deploy filebrowser and auto-restart if ConfigMap changed
./scripts/deploy-with-configmap-restart.sh apps/nas/filebrowser nas
```

### Script 4: Makefile Integration

Add these targets to your `Makefile`:

```makefile
.PHONY: validate-configmaps restart-configmap-pods

validate-configmaps: ## Validate ConfigMap references for an app (Usage: make validate-configmaps app=filebrowser)
	@./scripts/validate-configmap-refs.sh apps/nas/$(app)

restart-configmap-pods: ## Restart pods after ConfigMap update (Usage: make restart-configmap-pods namespace=nas configmap=filebrowser-scripts)
	@./scripts/restart-configmap-pods.sh $(namespace) $(configmap)

deploy-with-restart: ## Deploy app and restart if ConfigMap updated (Usage: make deploy-with-restart app=filebrowser namespace=nas)
	@./scripts/deploy-with-configmap-restart.sh apps/nas/$(app) $(namespace)
```

Usage:
```bash
# Validate before deploying
make validate-configmaps app=filebrowser

# Deploy with automatic restart
make deploy-with-restart app=filebrowser namespace=nas

# Manual restart after changes
make restart-configmap-pods namespace=nas configmap=filebrowser-scripts
```

## Checklist for New Apps with ConfigMaps

When adding a new app that uses `configMapGenerator`:

- [ ] Add `namespace:` field to `kustomization.yaml`
- [ ] Add `disableNameSuffixHash: true` to ConfigMap generator options
- [ ] Reference ConfigMap by base name only (no hash) in deployments
- [ ] Run validation: `./scripts/validate-configmap-refs.sh apps/<namespace>/<app>`
- [ ] Test deployment: `kubectl apply -k apps/<namespace>/<app> --dry-run=client`
- [ ] Deploy using: `./scripts/deploy-with-configmap-restart.sh apps/<namespace>/<app> <namespace>`
- [ ] Document ConfigMap update procedure in app's README

## When to Use Hash Suffixes

Consider keeping hash suffixes (`disableNameSuffixHash: false`) when:

1. You have Kustomize 4.5+ with reliable name transformer
2. ConfigMap content changes frequently
3. You need automatic rolling updates on ConfigMap changes
4. You're comfortable debugging name transformer issues
5. You test the full Kustomize build before every deployment

For most cases, especially in this project, **disabling hash suffixes provides better reliability with minimal trade-offs**.

## References

- FileBrowser ConfigMap issue: [`plans/filebrowser-configmap-fix.md`](../plans/filebrowser-configmap-fix.md)
- FileBrowser debug notes: [`docs/filebrowser-debug.md`](filebrowser-debug.md)
- Kustomize ConfigMap generator docs: https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/configmapgenerator/
- Related fix in qBittorrent: [`apps/networking/qbittorrent/kustomization.yaml`](../apps/networking/qbittorrent/kustomization.yaml)

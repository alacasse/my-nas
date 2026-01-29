# Execution Plan: Fix Homepage Configuration Issues

## Overview

This plan addresses the issues identified in code review of the homepage configuration changes. It provides step-by-step instructions to fix critical and optional issues.

## Issues Summary

| Priority | Issue | File |
|----------|-------|------|
| CRITICAL | Accidentally committed binary file | `null` |
| HIGH | ConfigMap hash suffix disabled prevents auto-rollout | `apps/networking/homepage/kustomization.yaml` |
| MEDIUM | DOMAIN_NAME uses different pattern than other env vars | `apps/networking/homepage/deployment.yaml` |
| LOW | Empty placeholder config file | `apps/networking/homepage/config/docker.yaml` |

---

## Phase 1: Critical Fixes (Required Before Merge)

### Step 1.1: Remove Accidental `null` File

**Action:** Delete the accidentally committed binary file.

```bash
git rm null
git commit -m "Remove accidentally committed null file"
```

**Verification:**
```bash
git status  # Should not show null file
```

---

### Step 1.2: Address ConfigMap Hash Suffix Issue

**Problem:** `disableNameSuffixHash: true` prevents automatic pod rollout when config files change.

**Option A: Remove disableNameSuffixHash (Recommended)**

Remove the `disableNameSuffixHash` setting to allow Kustomize to append content hashes to ConfigMap names. This ensures pods automatically restart when configs change.

**File:** `apps/networking/homepage/kustomization.yaml`

```yaml
# BEFORE
generatorOptions:
  disableNameSuffixHash: true

# AFTER
generatorOptions:
  # Note: Hash suffix enabled (default) ensures pods restart on config changes
  # The replacement targets will automatically match the hashed name
```

**File:** `clusters/dev/homepage/kustomization.yaml` and `clusters/prod/homepage/kustomization.yaml`

The `behavior: merge` in overlays will work correctly with hashed names since Kustomize handles the name resolution.

**Option B: Document Manual Restart Process**

If you keep `disableNameSuffixHash: true`, add documentation and a helper script:

```bash
# scripts/restart-homepage.sh
#!/bin/bash
kubectl rollout restart deployment/homepage -n dashboard
```

Add to docs:
```markdown
## Note on Config Changes

When modifying homepage configuration files, you must manually restart the deployment:

```bash
./scripts/restart-homepage.sh
```
```

---

## Phase 2: Consistency Improvements (Optional but Recommended)

### Step 2.1: Standardize DOMAIN_NAME Pattern

**Problem:** `DOMAIN_NAME` uses `valueFrom.configMapKeyRef` while other env vars use `replacements`.

**Goal:** Use consistent `replacements` pattern for all environment-specific values.

**File:** `apps/networking/homepage/deployment.yaml`

```yaml
# BEFORE
env:
- name: HOMEPAGE_CONFIG_DIR
  value: /app/config
- name: DOMAIN_NAME
  valueFrom:
    configMapKeyRef:
      name: homepage-config
      key: domain_name
- name: HOMEPAGE_VAR_DOMAIN_NAME
  value: PLACEHOLDER
- name: HOMEPAGE_ALLOWED_HOSTS
  value: PLACEHOLDER

# AFTER
env:
- name: HOMEPAGE_CONFIG_DIR
  value: /app/config
- name: DOMAIN_NAME
  value: PLACEHOLDER  # Replaced by cluster overlays
- name: HOMEPAGE_VAR_DOMAIN_NAME
  value: PLACEHOLDER  # Replaced by cluster overlays
- name: HOMEPAGE_ALLOWED_HOSTS
  value: PLACEHOLDER  # Replaced by cluster overlays
```

**File:** `clusters/dev/kustomization.yaml`

Add to `replacements` section:
```yaml
replacements:
  # ... existing replacements ...
  - source:
      kind: ConfigMap
      name: cluster-vars
      fieldPath: data.DOMAIN_NAME
    targets:
      - select:
          kind: Deployment
          name: homepage
        fieldPaths:
          - spec.template.spec.containers.0.env.[name=DOMAIN_NAME].value
      - select:
          kind: Deployment
          name: homepage
        fieldPaths:
          - spec.template.spec.containers.0.env.[name=HOMEPAGE_VAR_DOMAIN_NAME].value
```

**File:** `clusters/prod/kustomization.yaml`

Make the same addition as above.

**Cleanup:** Remove `domain_name` from ConfigMapGenerator since it's now handled by replacements:

**File:** `apps/networking/homepage/kustomization.yaml`
```yaml
configMapGenerator:
  - name: homepage-config
    files:
      # Remove: - domain_name=config/domain_name.dev
      - settings.yaml=config/settings.yaml
      - services.yaml=config/services.yaml
      - bookmarks.yaml=config/bookmarks.yaml
      - widgets.yaml=config/widgets.yaml
      - docker.yaml=config/docker.yaml
      - kubernetes.yaml=config/kubernetes.yaml
```

**Cleanup:** Remove domain_name files from cluster overlays since they're no longer needed:
```bash
git rm clusters/dev/homepage/domain_name.dev
git rm clusters/prod/homepage/domain_name.prod
```

Update cluster overlay kustomizations to remove the configMapGenerator since it no longer adds anything:

**File:** `clusters/dev/homepage/kustomization.yaml`
```yaml
# BEFORE
configMapGenerator:
  - name: homepage-config
    behavior: merge
    files:
      - domain_name=domain_name.dev

# AFTER
# ConfigMapGenerator removed - domain now handled by replacements
```

---

### Step 2.2: Remove or Populate Empty docker.yaml

**Option A: Remove docker.yaml** (Recommended unless you need Docker integration)

```bash
git rm apps/networking/homepage/config/docker.yaml
```

Update `apps/networking/homepage/kustomization.yaml`:
```yaml
configMapGenerator:
  - name: homepage-config
    files:
      - settings.yaml=config/settings.yaml
      - services.yaml=config/services.yaml
      - bookmarks.yaml=config/bookmarks.yaml
      - widgets.yaml=config/widgets.yaml
      # Remove: - docker.yaml=config/docker.yaml
      - kubernetes.yaml=config/kubernetes.yaml
```

**Option B: Populate with actual Docker configuration**

If you have Docker hosts to monitor, populate `docker.yaml` with actual configuration per [Homepage Docker docs](https://gethomepage.dev/latest/configs/docker/).

---

## Phase 3: Testing & Verification

### Step 3.1: Build Verification

Test that Kustomize builds work for both environments:

```bash
# Dev environment
kustomize build clusters/dev > /dev/null && echo "Dev build: OK"

# Prod environment  
kustomize build clusters/prod > /dev/null && echo "Prod build: OK"
```

### Step 3.2: ConfigMap Content Verification

Verify the generated ConfigMaps have correct content:

```bash
# Check dev ConfigMap
kustomize build clusters/dev | grep -A 50 "kind: ConfigMap" | grep -A 30 "name: homepage-config"

# Check prod ConfigMap
kustomize build clusters/prod | grep -A 50 "kind: ConfigMap" | grep -A 30 "name: homepage-config"
```

### Step 3.3: Deployment Env Var Verification

Verify environment variables are correctly set:

```bash
# Check dev deployment env vars
kustomize build clusters/dev | grep -A 30 "name: homepage" | grep -A 20 "env:"

# Check prod deployment env vars  
kustomize build clusters/prod | grep -A 30 "name: homepage" | grep -A 20 "env:"
```

Expected output should show:
- `HOMEPAGE_CONFIG_DIR: /app/config`
- `DOMAIN_NAME: nas.test` (dev) or `nas.mydomain.com` (prod)
- `HOMEPAGE_VAR_DOMAIN_NAME: nas.test` (dev) or `nas.mydomain.com` (prod)
- `HOMEPAGE_ALLOWED_HOSTS: nas.test` (dev) or `nas.mydomain.com` (prod)

### Step 3.4: Deploy to Dev

```bash
# Apply to dev environment
kustomize build clusters/dev | kubectl apply -f -

# Wait for rollout
kubectl rollout status deployment/homepage -n dashboard

# Verify env vars in pod
kubectl exec -n dashboard deploy/homepage -- env | grep -E "DOMAIN|HOMEPAGE"

# Verify services.yaml substitution
kubectl exec -n dashboard deploy/homepage -- cat /app/config/services.yaml | head -20

# Test homepage API
kubectl port-forward -n dashboard svc/homepage 8080:3000 &
curl -s http://localhost:8080/api/services | head -50
```

---

## Files to Modify Summary

| File | Change |
|------|--------|
| `null` | DELETE - Accidental binary file |
| `apps/networking/homepage/kustomization.yaml` | Remove `disableNameSuffixHash`, optionally remove docker.yaml reference |
| `apps/networking/homepage/deployment.yaml` | Change DOMAIN_NAME to use PLACEHOLDER pattern (optional) |
| `apps/networking/homepage/config/docker.yaml` | DELETE or populate (optional) |
| `clusters/dev/kustomization.yaml` | Add DOMAIN_NAME to replacements (optional) |
| `clusters/prod/kustomization.yaml` | Add DOMAIN_NAME to replacements (optional) |
| `clusters/dev/homepage/kustomization.yaml` | Remove configMapGenerator section (if doing optional Step 2.1) |
| `clusters/prod/homepage/kustomization.yaml` | Remove configMapGenerator section (if doing optional Step 2.1) |
| `clusters/dev/homepage/domain_name.dev` | DELETE (if doing optional Step 2.1) |
| `clusters/prod/homepage/domain_name.prod` | DELETE (if doing optional Step 2.1) |

---

## Decision Matrix

| Issue | Quick Fix | Proper Fix | Recommendation |
|-------|-----------|------------|----------------|
| `null` file | `git rm null` | Same | Required |
| Hash suffix | Keep `disableNameSuffixHash`, add docs | Remove it, let Kustomize handle it | Quick fix for now |
| DOMAIN_NAME pattern | Leave as-is | Use replacements (Step 2.1) | Optional - current works |
| docker.yaml | Leave as-is | Remove it (Step 2.2) | Optional cleanup |

---

## Commit Strategy

### Commit 1: Critical Fixes
```bash
git rm null
git commit -m "Remove accidentally committed null file

Clean up binary artifact from previous commit."
```

### Commit 2: ConfigMap Hash (if changing)
```bash
# Edit files...
git add apps/networking/homepage/kustomization.yaml
git commit -m "Enable ConfigMap hash suffix for automatic rollouts

Remove disableNameSuffixHash to ensure pods restart when
homepage configuration files change."
```

### Commit 3: Consistency Improvements (optional)
```bash
# Edit files...
git add -A
git commit -m "Standardize DOMAIN_NAME env var handling

Use replacements pattern for DOMAIN_NAME to match other env vars.
Removes redundant configMapGenerator merge in cluster overlays."
```

### Commit 4: Cleanup (optional)
```bash
git rm apps/networking/homepage/config/docker.yaml
# Update kustomization.yaml...
git commit -m "Remove empty docker.yaml placeholder

Clean up unused configuration file."
```

---

## Rollback Plan

If issues occur after deployment:

```bash
# Rollback to previous revision
kubectl rollout undo deployment/homepage -n dashboard

# Or revert git changes
git revert HEAD
git push
```


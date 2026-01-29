# Execution Plan: Fix Homepage Custom Services Display (Technical Debt)

## Overview

This execution plan addresses the technical debt identified in `plan-homepage-custom-services-fix.md`. The current implementation has redundant and potentially destructive patches in cluster kustomization files.

### Problem

The patches in `clusters/dev/kustomization.yaml` and `clusters/prod/kustomization.yaml` that add `HOMEPAGE_VAR_DOMAIN_NAME` and `HOMEPAGE_ALLOWED_HOSTS` environment variables have two issues:

1. **Redundancy**: The patch hardcodes values, but the `replacements` section immediately overwrites them from `cluster-vars` ConfigMap
2. **Destructive Operation**: The patch uses `op: add` on path `/spec/template/spec/containers/0/env` which replaces the entire env array, potentially losing `HOMEPAGE_CONFIG_DIR` and `DOMAIN_NAME` from the base

### Solution

Remove the redundant patches from cluster kustomizations and add placeholder env vars to the base deployment. The `replacements` section alone is sufficient to set environment-specific values.

---

## Phase 1: Update Base Deployment

### Step 1.1: Add Placeholder Environment Variables

**File**: `apps/networking/homepage/deployment.yaml`

Add placeholder environment variables for `HOMEPAGE_VAR_DOMAIN_NAME` and `HOMEPAGE_ALLOWED_HOSTS` to the base deployment. These will be overwritten by the `replacements` section in cluster overlays.

**Current env section** (lines 37-44):
```yaml
env:
- name: HOMEPAGE_CONFIG_DIR
  value: /app/config
- name: DOMAIN_NAME
  valueFrom:
    configMapKeyRef:
      name: homepage-config
      key: domain_name
```

**Updated env section**:
```yaml
env:
- name: HOMEPAGE_CONFIG_DIR
  value: /app/config
- name: DOMAIN_NAME
  valueFrom:
    configMapKeyRef:
      name: homepage-config
      key: domain_name
- name: HOMEPAGE_VAR_DOMAIN_NAME
  value: PLACEHOLDER  # Replaced by cluster overlays via replacements
- name: HOMEPAGE_ALLOWED_HOSTS
  value: PLACEHOLDER  # Replaced by cluster overlays via replacements
```

---

## Phase 2: Remove Redundant Patches

### Step 2.1: Remove Patch from Dev Cluster

**File**: `clusters/dev/kustomization.yaml`

Remove the entire homepage Deployment patch (lines 67-77):

```yaml
- target:
    kind: Deployment
    name: homepage
  patch: |-
    - op: add
      path: /spec/template/spec/containers/0/env
      value:
        - name: HOMEPAGE_VAR_DOMAIN_NAME
          value: nas.test
        - name: HOMEPAGE_ALLOWED_HOSTS
          value: nas.test
```

**Note**: The replacements section (lines 129-149) will continue to work and overwrite the PLACEHOLDER values from the base deployment.

### Step 2.2: Remove Patch from Prod Cluster

**File**: `clusters/prod/kustomization.yaml`

Remove the entire homepage Deployment patch (lines 49-59):

```yaml
- target:
    kind: Deployment
    name: homepage
  patch: |-
    - op: add
      path: /spec/template/spec/containers/0/env
      value:
        - name: HOMEPAGE_VAR_DOMAIN_NAME
          value: nas.mydomain.com
        - name: HOMEPAGE_ALLOWED_HOSTS
          value: nas.mydomain.com
```

**Note**: The replacements section (lines 111-130) will continue to work and overwrite the PLACEHOLDER values from the base deployment.

---

## Phase 3: Validation

### Step 3.1: Validate Dev Environment

```bash
kustomize build clusters/dev > /tmp/dev-manifests.yaml

# Verify the deployment has all expected env vars
grep -A 30 "kind: Deployment" /tmp/dev-manifests.yaml | grep -A 20 "name: homepage" | grep -A 15 "env:"

# Expected env vars:
# - HOMEPAGE_CONFIG_DIR: /app/config
# - DOMAIN_NAME: (valueFrom configMapKeyRef)
# - HOMEPAGE_VAR_DOMAIN_NAME: nas.test
# - HOMEPAGE_ALLOWED_HOSTS: nas.test
```

### Step 3.2: Validate Prod Environment

```bash
kustomize build clusters/prod > /tmp/prod-manifests.yaml

# Verify the deployment has all expected env vars
grep -A 30 "kind: Deployment" /tmp/prod-manifests.yaml | grep -A 20 "name: homepage" | grep -A 15 "env:"

# Expected env vars:
# - HOMEPAGE_CONFIG_DIR: /app/config
# - DOMAIN_NAME: (valueFrom configMapKeyRef)
# - HOMEPAGE_VAR_DOMAIN_NAME: nas.mydomain.com
# - HOMEPAGE_ALLOWED_HOSTS: nas.mydomain.com
```

---

## Phase 4: Deployment

### Step 4.1: Apply to Dev Cluster

```bash
kustomize build clusters/dev | kubectl apply -f -
```

### Step 4.2: Verify Deployment

```bash
# Check deployment has correct env vars
kubectl get deploy -n dashboard homepage -o jsonpath='{.spec.template.spec.containers[0].env}'

# Verify ConfigMap has correct domain
kubectl get configmap -n dashboard homepage-config -o yaml | grep domain_name

# Check pod is running
kubectl get pods -n dashboard -l app=homepage

# View logs to ensure no errors
kubectl logs -n dashboard -l app=homepage
```

### Step 4.3: Test Homepage Display

```bash
# Port-forward to access homepage
kubectl port-forward -n dashboard svc/homepage 8080:3000

# Then open http://localhost:8080 in browser
# Verify:
# 1. Service URLs show actual domain (not {{HOMEPAGE_VAR_DOMAIN_NAME}} literal)
# 2. Custom services are displayed (not default skeleton groups)
```

---

## Rollback Procedure

If issues occur, restore from the previous state by reverting the changes:

1. Restore original `apps/networking/homepage/deployment.yaml` (remove the two placeholder env vars)
2. Restore original patches in `clusters/dev/kustomization.yaml`
3. Restore original patches in `clusters/prod/kustomization.yaml`
4. Re-apply: `kustomize build clusters/dev | kubectl apply -f -`

---

## Expected Outcome

After this fix:
1. ✅ No redundant patches in cluster kustomization files
2. ✅ All environment variables present in deployment (no destructive replacement)
3. ✅ Values correctly set via `replacements` from `cluster-vars` ConfigMap
4. ✅ Homepage displays correct service URLs with actual domain names
5. ✅ Homepage shows custom services from ConfigMap (not default skeleton groups)

---

## Files Modified

| File | Change |
|------|--------|
| `apps/networking/homepage/deployment.yaml` | Add HOMEPAGE_VAR_DOMAIN_NAME and HOMEPAGE_ALLOWED_HOSTS placeholder env vars |
| `clusters/dev/kustomization.yaml` | Remove redundant homepage Deployment patch |
| `clusters/prod/kustomization.yaml` | Remove redundant homepage Deployment patch |

---

## References

- Original Plan: `plans/plan-homepage-custom-services-fix.md`
- [Kustomize Replacements Documentation](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/replacements/)
- [Homepage Environment Variables](https://gethomepage.dev/latest/configs/)

# Plan: Fix Homepage Custom Services Display

## Status: ✅ IMPLEMENTED

**Created**: 2026-01-29
**Updated**: 2026-01-29 - Implementation complete

## Problem Statement

Homepage displays literal `{{HOMEPAGE_VAR_DOMAIN_NAME}}` text in service URLs instead of actual domain values, AND shows default skeleton services ("My First Group", "My Second Group", "My Third Group") instead of custom services from ConfigMap.

## Root Cause Analysis

### Issue 1: Template Variables Not Replaced

Homepage supports `{{HOMEPAGE_VAR_*}}` syntax to substitute environment variables into config files. The `{{HOMEPAGE_VAR_DOMAIN_NAME}}` placeholder expects a `DOMAIN_NAME` environment variable to exist.

## Solution Implemented

### 1. DOMAIN_NAME Environment Variable

Added `DOMAIN_NAME` env var reference in [`deployment.yaml`](../apps/networking/homepage/deployment.yaml) pointing to ConfigMap key `domain_name`.

### 2. ConfigMapGenerator

Updated [`kustomization.yaml`](../apps/networking/homepage/kustomization.yaml) to generate ConfigMap from config files.

### 3. Environment-Specific Overlays

| Environment | Domain | Location |
|------------|--------|----------|
| Dev | `nas.test` | [`clusters/dev/homepage/`](../clusters/dev/homepage) |
| Prod | `nas.mydomain.com` | [`clusters/prod/homepage/`](../clusters/prod/homepage) |

## Files Created/Modified

| File | Change |
|------|--------|
| `apps/networking/homepage/deployment.yaml` | Added DOMAIN_NAME env var |
| `apps/networking/homepage/kustomization.yaml` | Updated - ConfigMapGenerator |
| `apps/networking/homepage/config/*.yaml` | NEW - Config files |
| `clusters/dev/homepage/kustomization.yaml` | NEW - Dev overlay |
| `clusters/dev/homepage/domain_name.dev` | NEW - `nas.test` |
| `clusters/prod/homepage/kustomization.yaml` | NEW - Prod overlay |
| `clusters/prod/homepage/domain_name.prod` | NEW - `nas.mydomain.com` |
| `clusters/dev/kustomization.yaml` | Added homepage overlay |
| `clusters/prod/kustomization.yaml` | Added homepage overlay, updated domain |

## Files Removed

| File | Reason |
|------|--------|
| `apps/networking/homepage/Dockerfile` | Not needed - homepage supports runtime env var substitution |
| `apps/networking/homepage/configmap.yaml` | Replaced by ConfigMapGenerator |
| `.github/workflows/build-homepage.yaml` | Not needed without custom image |

## Deployment Commands

```bash
# Dev environment
kustomize build clusters/dev | kubectl apply -f -

# Prod environment
kustomize build clusters/prod | kubectl apply -f -
```

## Verification

```bash
# Verify ConfigMap has correct domain
kubectl get configmap -n dashboard homepage-config -o yaml | grep domain_name

# Verify deployment has env var
kubectl get deploy -n dashboard homepage -o jsonpath='{.spec.template.spec.containers[0].env}'
```

## Technical Debt / Issues

### Issue: Redundant Patch in Cluster Kustomization

The patches in `clusters/dev/kustomization.yaml` and `clusters/prod/kustomization.yaml` that add `HOMEPAGE_VAR_DOMAIN_NAME` and `HOMEPAGE_ALLOWED_HOSTS` environment variables have two problems:

1. **Redundancy**: The patch hardcodes values (e.g., `nas.test`), but the `replacements` section immediately overwrites them from `cluster-vars` ConfigMap. The patch values are never used.

2. **Destructive Operation**: The patch uses `op: add` on path `/spec/template/spec/containers/0/env`. Since this path already exists in the base deployment, JSON Patch semantics cause it to **replace the entire array**, potentially losing the `HOMEPAGE_CONFIG_DIR` and `DOMAIN_NAME` env vars from the base.

### HOMEPAGE_ALLOWED_HOSTS Consideration

`HOMEPAGE_ALLOWED_HOSTS` is a security feature that prevents DNS rebinding attacks by validating the `Host` header. It specifies which hostnames are permitted to access Homepage.

**On a home network:**
- If using Traefik ingress (which this project does), Traefik already handles Host header routing and validation
- If Homepage is only accessible internally (not exposed to internet), the risk of DNS rebinding is minimal
- You may be able to omit `HOMEPAGE_ALLOWED_HOSTS` entirely and rely on Traefik for security

**Recommendation for home use:** Consider removing `HOMEPAGE_ALLOWED_HOSTS` and letting Traefik handle host validation. This simplifies configuration while maintaining security through the ingress layer.

### Recommended Fix

Remove the patch from both `clusters/dev/kustomization.yaml` and `clusters/prod/kustomization.yaml`. The `replacements` section alone is sufficient to set environment-specific values. If the env vars don't exist in the base deployment, add placeholder values there first:

```yaml
# In apps/networking/homepage/deployment.yaml
env:
  - name: HOMEPAGE_CONFIG_DIR
    value: /app/config
  - name: DOMAIN_NAME
    valueFrom:
      configMapKeyRef:
        name: homepage-config
        key: domain_name
  # Optional: Only if you want extra security beyond Traefik
  - name: HOMEPAGE_ALLOWED_HOSTS
    value: PLACEHOLDER  # Replaced by cluster overlays
```

## References

- [Homepage Documentation](https://gethomepage.dev/)
- [Homepage Environment Variables](https://gethomepage.dev/latest/configs/)
- [Homepage GitHub](https://github.com/gethomepage/homepage)

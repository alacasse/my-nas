# Plan: Fix Homepage Custom Services Display

## Status: ⏳ FUTURE TASK

**Created**: 2026-01-29
**Priority**: Low (cosmetic issue - API works correctly)

## Problem Statement

Homepage displays default skeleton services ("My First Group", "My Second Group", "My Third Group") instead of custom services from ConfigMap, despite the API returning correct data.

## Root Cause Analysis

Homepage is a Next.js SSG (Static Site Generation) application. The HTML page is pre-rendered at Docker image build time with the skeleton configuration embedded in a `__NEXT_DATA__` script tag. While the `/api/services` endpoint correctly returns our custom services at runtime, the initial page HTML still shows the build-time skeleton data.

### Technical Details

1. **Pre-rendered HTML** (`/app/.next/server/pages/en.html`) contains hardcoded services:
   ```json
   {"name":"My First Group","services":[{"name":"My First Service"...}]}
   ```

2. **API works correctly**:
   ```bash
   kubectl exec -n dashboard deploy/homepage -- wget -q -O - http://localhost:3000/api/services
   # Returns: [{"name":"Management","services":[{"name":"Portainer",...}]}]
   ```

3. **SWR Revalidation**: Homepage uses SWR (stale-while-revalidate) to update data client-side, but the initial render shows the pre-built skeleton.

## Current State

- ConfigMap: [`apps/networking/homepage/configmap.yaml`](../apps/networking/homepage/configmap.yaml) - Contains correct services configuration
- Deployment: [`apps/networking/homepage/deployment.yaml`](../apps/networking/homepage/deployment.yaml) - Init container copies ConfigMap to /app/config
- Config in pod: `/app/config/services.yaml` contains correct services
- API Response: Returns correct services (Management, Media, Monitoring groups)
- Page Display: Shows skeleton services (My First Group, etc.)

## Proposed Solutions

### Option A: Custom Docker Image (Recommended)

Build a custom homepage Docker image with the correct configuration baked in.

**Pros**:
- Clean solution - correct services shown immediately
- No client-side revalidation delay
- Full control over configuration

**Cons**:
- Need to maintain custom image
- Rebuild required for config changes

**Implementation**:
1. Create Dockerfile extending `ghcr.io/gethomepage/homepage:latest`
2. Copy custom config files during build
3. Trigger Next.js rebuild to pre-render with custom config
4. Push to private registry or GHCR
5. Update deployment to use custom image

```dockerfile
FROM ghcr.io/gethomepage/homepage:latest

# Copy custom configuration
COPY config/services.yaml /app/config/services.yaml
COPY config/settings.yaml /app/config/settings.yaml
COPY config/bookmarks.yaml /app/config/bookmarks.yaml
COPY config/widgets.yaml /app/config/widgets.yaml

# Rebuild to include new config in SSG
RUN npm run build
```

### Option B: Alternative Dashboard

Replace homepage with a different dashboard application that supports runtime configuration.

**Candidates**:
- **Dashy**: YAML-based config, runtime configuration
- **Heimdall**: Simple dashboard, database-backed
- **Organizr**: Feature-rich, PHP-based
- **Homer**: Static config, simple deployment

**Pros**:
- Many alternatives support runtime config natively
- No custom image maintenance

**Cons**:
- Different UI/features than homepage
- Migration effort

### Option C: Client-Side Wait (Current Workaround)

Accept that the initial load shows skeleton, rely on SWR to update.

**Investigation Needed**:
- Check if SWR revalidation is actually triggering
- Check browser console for errors
- Check if there are CORS or network issues

**Debugging Steps**:
```bash
# Check if API is being called from browser (in Traefik logs)
kubectl logs -n kube-system -l app.kubernetes.io/name=traefik | grep api/services

# Check homepage logs for errors
kubectl logs -n dashboard deploy/homepage

# Test from browser DevTools Network tab
# Should see request to /api/services after page load
```

## Files to Modify

For Option A:
- NEW: `apps/networking/homepage/Dockerfile`
- NEW: `apps/networking/homepage/config/` directory
- UPDATE: `apps/networking/homepage/deployment.yaml` - change image reference

## Acceptance Criteria

- [ ] Homepage displays custom services (Portainer, Filebrowser, qBittorrent, etc.)
- [ ] No skeleton services visible
- [ ] Page loads with correct services immediately (no flicker)

## References

- [Homepage Documentation](https://gethomepage.dev/)
- [Homepage GitHub](https://github.com/gethomepage/homepage)
- [Next.js SSG](https://nextjs.org/docs/pages/building-your-application/rendering/static-site-generation)
- [SWR Documentation](https://swr.vercel.app/)

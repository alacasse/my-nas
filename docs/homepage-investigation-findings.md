# Homepage Variable Substitution Investigation

**Date:** 2026-01-29  
**Investigator:** Code Mode  
**Pod:** homepage-5b59f8d6d9-lxnv5 (dashboard namespace)

## Summary

The variable substitution for `{{HOMEPAGE_VAR_DOMAIN_NAME}}` in `apps/networking/homepage/config/services.yaml` **IS working correctly**. The issue observed in the browser is due to API access problems, not substitution failure.

## Investigation Steps

### 1. Environment Variables Check

Verified the environment variable is set correctly in the pod:

```bash
kubectl exec -n dashboard homepage-5b59f8d6d9-lxnv5 -- env | grep HOMEPAGE_VAR
```

**Result:**
```
HOMEPAGE_VAR_DOMAIN_NAME=nas.test
HOMEPAGE_ALLOWED_HOSTS=nas.test
```

✅ **Status:** Environment variable correctly set.

### 2. Config File Verification

Checked the services.yaml file inside the container:

```bash
kubectl exec -n dashboard homepage-5b59f8d6d9-lxnv5 -- cat /app/config/services.yaml
```

**Result:** File contains the placeholder syntax:
```yaml
- Management:
    - Portainer:
        href: http://portainer.{{HOMEPAGE_VAR_DOMAIN_NAME}}:8888
        description: Container Management
        icon: portainer
```

✅ **Status:** Config file mounted correctly.

### 3. API Test - The Smoking Gun

Tested the services API endpoint from within the pod:

```bash
kubectl exec -n dashboard homepage-5b59f8d6d9-lxnv5 -- wget -qO- http://localhost:3000/api/services
```

**Result:**
```json
[
  {
    "name": "Management",
    "services": [
      {
        "name": "Portainer",
        "href": "http://portainer.nas.test:8888",
        "description": "Container Management",
        "icon": "portainer",
        "weight": 100,
        "type": "service",
        "widgets": []
      },
      {
        "name": "Filebrowser",
        "href": "https://files.nas.test:8443",
        "description": "File Management",
        "icon": "filebrowser",
        "weight": 200,
        "type": "service",
        "widgets": []
      }
    ],
    "groups": []
  },
  {
    "name": "Media",
    "services": [
      {
        "name": "qBittorrent",
        "href": "https://torrent.nas.test:8443",
        "description": "Torrent Client",
        "icon": "qbittorrent",
        "weight": 100,
        "type": "service",
        "widgets": []
      }
    ],
    "groups": []
  },
  {
    "name": "Monitoring",
    "services": [
      {
        "name": "Grafana",
        "href": "http://grafana.nas.test:8888",
        "description": "Metrics Dashboard",
        "icon": "grafana",
        "weight": 100,
        "type": "service",
        "widgets": []
      },
      {
        "name": "Prometheus",
        "href": "http://prometheus.nas.test:8888",
        "description": "Metrics Database",
        "icon": "prometheus",
        "weight": 200,
        "type": "service",
        "widgets": []
      }
    ],
    "groups": []
  }
]
```

✅ **Status:** **SUBSTITUTION IS WORKING!** All URLs correctly show `nas.test` instead of `{{HOMEPAGE_VAR_DOMAIN_NAME}}`.

### 4. Code Analysis

Located the substitution logic in `/app/.next/server/chunks/1782.js` (function `l`, exported as `Qj`):

```javascript
function l(a){
  let b = a;
  if (b.includes("{{")) {
    let a;
    // Get env vars starting with HOMEPAGE_VAR_ or HOMEPAGE_FILE_
    (!(a = i().get(n)) && (a = Object.entries(process.env).filter(([a]) => a.includes(o) || a.includes(p)), i().put(n, a)), a)
    .forEach(([a, c]) => {
      if (a.startsWith(o)) 
        b = b.replaceAll(`{{${a}}}`, c);  // Replace {{HOMEPAGE_VAR_*}} with value
      else if (a.startsWith(p)) {
        let d = (0, e.readFileSync)(c, "utf8");
        b = b.replaceAll(`{{${a}}}`, d)  // Replace {{HOMEPAGE_FILE_*}} with file content
      }
    });
  }
  return b;
}
```

The substitution function:
1. Looks for `{{` in the file content
2. Finds all environment variables starting with `HOMEPAGE_VAR_` or `HOMEPAGE_FILE_`
3. Replaces `{{HOMEPAGE_VAR_XXX}}` with the corresponding env var value
4. Replaces `{{HOMEPAGE_FILE_XXX}}` with the content of the file specified in the env var

### 5. Services Loading Code

In `/app/.next/server/chunks/7655.js`, the services loading function (`nS`):

```javascript
async function r() {
  (0, k.Ay)("services.yaml");  // Verify file exists
  let a = g().join(k.d$, "services.yaml"),
      b = await e.promises.readFile(a, "utf8"),
      c = (0, k.Qj)(b),        // <-- APPLY SUBSTITUTION HERE
      d = j.default.load(c);   // Parse YAML
  // ... transform and return
}
```

✅ **Status:** Substitution is applied when loading services.yaml.

### 6. Manual Substitution Test

Ran the substitution logic manually in the pod:

```bash
node -e "
const fs = require('fs');
const content = fs.readFileSync('/app/config/services.yaml', 'utf8');
let b = content;
const o = 'HOMEPAGE_VAR_';
const envVars = Object.entries(process.env).filter(([a]) => a.includes(o));
envVars.forEach(([a,c]) => {
  if (a.startsWith(o)) {
    b = b.replaceAll('{{' + a + '}}', c);
  }
});
console.log(b);
"
```

**Result:** Correctly output the YAML with all `{{HOMEPAGE_VAR_DOMAIN_NAME}}` replaced with `nas.test`.

## The Real Issue: Browser API Access

The browser shows skeleton services ("My First Group", "My Second Group", "My Third Group") because **the browser cannot access the API endpoints**.

### Evidence:
- Browser console shows: `API Error` and `404 Not Found` errors
- Browser shows skeleton data (fallback when API fails)
- Direct API calls from within the pod work perfectly

### Root Cause:
Homepage's `HOMEPAGE_ALLOWED_HOSTS` environment variable is set to `nas.test`, but the browser may be accessing via a different host or there's a networking/routing issue preventing API access.

## Conclusion

| Aspect | Status |
|--------|--------|
| Environment variable set | ✅ Working |
| Config file mounted | ✅ Working |
| Substitution logic | ✅ Working |
| API returns correct data | ✅ Working |
| Browser display | ❌ Broken (API access issue) |

**The `{{HOMEPAGE_VAR_DOMAIN_NAME}}` substitution is working correctly.** The issue is not with substitution but with the browser's ability to access the homepage API endpoints.

## Recommendations

1. **Fix Browser API Access:**
   - Check Traefik/Ingress configuration for the dashboard namespace
   - Verify `HOMEPAGE_ALLOWED_HOSTS` includes all necessary hosts
   - Check for CORS issues if accessing via different origin

2. **To verify substitution is working:**
   ```bash
   # From within the pod
   kubectl exec -n dashboard deployment/homepage -- wget -qO- http://localhost:3000/api/services | jq '.[0].services[0].href'
   # Should output: "http://portainer.nas.test:8888"
   ```

3. **To test from local machine:**
   ```bash
   # Port-forward and test
   kubectl port-forward -n dashboard svc/homepage 8080:3000
   curl http://localhost:8080/api/services
   ```

#!/bin/bash
set -euo pipefail

# Validates that ConfigMap references in deployments match generated ConfigMaps

APP_PATH="${1:-apps/nas/filebrowser}"

echo "Validating ConfigMap references in ${APP_PATH}..."

# Build manifests
MANIFESTS=$(kubectl kustomize "${APP_PATH}")

# Extract ConfigMap names using grep/awk
CONFIGMAPS=$(echo "${MANIFESTS}" | awk '
  /^kind: ConfigMap/ { in_cm=1; next }
  in_cm && /^metadata:/ { in_meta=1; next }
  in_meta && /  name:/ { print $2; in_cm=0; in_meta=0 }
  /^---/ { in_cm=0; in_meta=0 }
')

# Extract ConfigMap references from volumes using grep/awk
REFERENCES=$(echo "${MANIFESTS}" | awk '
  /configMap:/ { in_cm_ref=1; next }
  in_cm_ref && /name:/ {
    # Remove leading spaces and extract name value
    gsub(/^[[:space:]]+/, "");
    gsub(/name:[[:space:]]*/, "");
    print $0;
    in_cm_ref=0;
  }
  /^[[:space:]]*- name:/ && !/configMap/ { in_cm_ref=0 }
')

if [ -z "${CONFIGMAPS}" ] && [ -z "${REFERENCES}" ]; then
  echo "✅ No ConfigMaps or references found"
  exit 0
fi

echo "Generated ConfigMaps:"
echo "${CONFIGMAPS}"
echo ""
echo "Deployment References:"
echo "${REFERENCES}"
echo ""

# Check for mismatches
MISMATCHES=0
while IFS= read -r ref; do
  [ -z "${ref}" ] && continue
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

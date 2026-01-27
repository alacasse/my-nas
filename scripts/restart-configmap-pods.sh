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
  ' || echo "")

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

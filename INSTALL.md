# kagent + Kubernetes MCP Server — Installation Guide

This guide provides step-by-step instructions to install `kagent` and a Kubernetes-native MCP (Model Context Protocol) server on macOS using Kind (Kubernetes-in-Docker).

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Create a Kind Cluster](#create-a-kind-cluster)
3. [Build and Deploy MCP Server](#build-and-deploy-mcp-server)
4. [Build and Deploy kagent](#build-and-deploy-kagent)
5. [Verify the Installation](#verify-the-installation)
6. [Test MCP API and kagent Interaction](#test-mcp-api-and-kagent-interaction)
7. [Cleanup](#cleanup)
8. [Next Steps](#next-steps)

---

## Prerequisites

Ensure the following tools are installed on macOS. Run these commands in a terminal:

```bash
# Install Homebrew (if not already installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Update Homebrew and install required tools
brew update
brew install git kubectl kind helm jq

# Install Docker Desktop (cask)
brew install --cask docker
```

After installing Docker Desktop, open it from Applications to start the Docker daemon, then confirm it's running:

```bash
docker version
```

---

## Create a Kind Cluster

Create a local Kind cluster named `kagent-dev`:

```bash
cat <<'EOF' > kind-config.yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    extraPortMappings:
      - containerPort: 80
        hostPort: 8080
        protocol: TCP
  - role: worker
EOF

kind create cluster --name kagent-dev --config kind-config.yaml
kubectl cluster-info --context kind-kagent-dev
```

Verify the cluster is running:

```bash
kubectl get nodes
kubectl get namespaces
```

---

## Build and Deploy MCP Server

The MCP server stores model contexts as Kubernetes ConfigMaps.

### Build the MCP Server Image

From the repository root:

```bash
docker build -t local/mcp-server:dev -f mcp-server/Dockerfile mcp-server
```

### Load the Image into Kind

```bash
kind load docker-image local/mcp-server:dev --name kagent-dev
```

### Deploy the MCP Server

Apply the Kubernetes manifests (creates namespace, RBAC, Deployment, Service):

```bash
kubectl apply -f mcp-server/k8s/manifests.yaml
```

### Check Pod Status

Wait for the pod to be running:

```bash
kubectl -n mcp get pods -w
```

You should see:

```
NAME                          READY   STATUS    RESTARTS   AGE
mcp-server-6bd995c49d-xxxxx   1/1     Running   0          30s
```

Press `Ctrl-C` to stop watching.

### Verify MCP Server Health

Port-forward the service to localhost:

```bash
kubectl -n mcp port-forward svc/mcp-server 8080:8080 &
```

Check the health endpoint:

```bash
curl http://localhost:8080/healthz
# Expected output: ok
```

---

## Build and Deploy kagent

### Build the kagent Image

If you have a Dockerfile in the repository root (or in a subdirectory), build the image:

```bash
# Example (adjust path as needed)
docker build -t local/kagent:dev .
```

If you don't have a Dockerfile yet, create a minimal one. For example:

```Dockerfile
FROM alpine:latest
RUN apk add --no-cache ca-certificates
COPY kagent /usr/local/bin/kagent
EXPOSE 8081
ENTRYPOINT ["/usr/local/bin/kagent"]
```

Build a binary first (if needed) or use your existing build process.

### Load the Image into Kind

```bash
kind load docker-image local/kagent:dev --name kagent-dev
```

### Deploy kagent

Create a deployment manifest (`kagent-deploy.yaml`):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kagent
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: kagent
  template:
    metadata:
      labels:
        app: kagent
    spec:
      containers:
      - name: kagent
        image: local/kagent:dev
        imagePullPolicy: IfNotPresent
        env:
        - name: MCP_SERVER_URL
          value: "http://mcp-server.mcp.svc.cluster.local:8080"
        - name: LOG_LEVEL
          value: "info"
        ports:
        - containerPort: 8081
---
apiVersion: v1
kind: Service
metadata:
  name: kagent
  namespace: default
spec:
  selector:
    app: kagent
  ports:
  - port: 8081
    targetPort: 8081
```

Apply the manifest:

```bash
kubectl apply -f kagent-deploy.yaml
```

### Check kagent Pod Status

```bash
kubectl get pods -l app=kagent -w
```

Press `Ctrl-C` to stop watching once the pod is running.

---

## Verify the Installation

### Check All Pods

```bash
kubectl get pods -A
```

You should see:
- `mcp-server-...` in the `mcp` namespace (1/1 Running)
- `kagent-...` in the `default` namespace (1/1 Running)

### View Logs

MCP server logs:

```bash
kubectl -n mcp logs -l app=mcp-server --tail=50
```

kagent logs:

```bash
kubectl logs -l app=kagent --tail=50
```

---

## Test MCP API and kagent Interaction

### Create a Model Context

Port-forward the MCP server (if not already running in background):

```bash
kubectl -n mcp port-forward svc/mcp-server 8080:8080 &
```

Create a sample context:

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{"name":"test-context","payload":{"prompt":"What is Kubernetes?"}}'
```

Expected response: HTTP 201 Created

### List Contexts

```bash
curl http://localhost:8080/contexts | jq .
```

Example output:

```json
{
  "test-context": {
    "prompt": "What is Kubernetes?"
  }
}
```

### Get a Specific Context

```bash
curl http://localhost:8080/contexts/test-context | jq .
```

### Verify ConfigMap Storage

```bash
kubectl -n mcp get configmap test-context -o yaml
```

### Delete a Context

```bash
curl -X DELETE http://localhost:8080/contexts/test-context
```

### Port-forward kagent (Optional)

If kagent exposes an HTTP endpoint (e.g., metrics or admin):

```bash
kubectl port-forward svc/kagent 8081:8081 &
curl http://localhost:8081/metrics
```

---

## Cleanup

When you're finished, tear down the local cluster:

```bash
# Stop any background port-forward processes
# Find PIDs with: jobs -l
# Then kill them: kill %1 %2 (or use PID numbers)

# Delete the Kind cluster
kind delete cluster --name kagent-dev

# Remove local Docker images (optional)
docker image rm local/mcp-server:dev local/kagent:dev || true
```

---

## Next Steps

### Production Hardening

- **TLS/mTLS**: Enable TLS for the MCP server and configure kagent to use client certificates.
- **Authentication**: Add token-based or OIDC authentication to the MCP API.
- **RBAC**: Refine Kubernetes RBAC policies for least-privilege access.
- **Secrets Management**: Use Kubernetes Secrets or external secret stores (Vault, AWS Secrets Manager) for credentials.
- **Monitoring**: Deploy Prometheus and Grafana for metrics; configure liveness and readiness probes.
- **Logging**: Aggregate logs using Fluentd or Loki; use structured logging.
- **High Availability**: Increase replicas, configure pod disruption budgets, and use persistent volumes if needed.
- **Ingress**: Expose services via an Ingress controller (nginx, traefik) with cert-manager for automated TLS certs.

### Development Workflow

- **CI/CD**: Set up GitHub Actions, GitLab CI, or Jenkins to build images, run tests, and deploy to staging/production.
- **Helm Charts**: Package the MCP server and kagent as Helm charts for easier version management.
- **Namespace Isolation**: Deploy kagent and MCP server in separate namespaces with NetworkPolicies for isolation.
- **Local Development**: Use Skaffold or Tilt for hot-reloading during development.

### Advanced Features

- **Custom Resource Definitions (CRDs)**: Replace ConfigMap storage with a dedicated CRD for model contexts.
- **Operator Pattern**: Build a Kubernetes operator to manage kagent lifecycle and scaling.
- **Multi-cluster**: Use tools like Argo CD or Flux for GitOps-based multi-cluster deployments.

---

## Troubleshooting

### MCP Server CrashLoopBackOff

Check logs:

```bash
kubectl -n mcp logs deployment/mcp-server --tail=200
```

Common issues:
- **Namespace permissions**: The server tries to create the `mcp` namespace. If the namespace already exists or the ServiceAccount lacks permissions, ensure the namespace is created via the manifests.
- **Image pull errors**: Ensure the image was loaded into Kind with `kind load docker-image`.

### kagent Cannot Reach MCP Server

Verify the service DNS:

```bash
kubectl -n mcp get svc mcp-server
```

Ensure the `MCP_SERVER_URL` environment variable in the kagent deployment uses the correct cluster DNS name:
`http://mcp-server.mcp.svc.cluster.local:8080`

Test connectivity from within the cluster:

```bash
kubectl run -it --rm debug --image=alpine --restart=Never -- sh
apk add curl
curl http://mcp-server.mcp.svc.cluster.local:8080/healthz
```

### Port-forward Fails

Ensure Docker Desktop is running and the Kind cluster is active:

```bash
kind get clusters
kubectl cluster-info
```

---

## Summary

You have successfully:

1. ✅ Installed prerequisites (Docker, kubectl, kind, etc.)
2. ✅ Created a local Kind cluster
3. ✅ Built and deployed a Kubernetes-native MCP server
4. ✅ Built and deployed kagent with MCP server integration
5. ✅ Verified the installation and tested the MCP API

For questions or issues, check the logs, review the manifests, and consult the troubleshooting section.

Happy coding! 🚀

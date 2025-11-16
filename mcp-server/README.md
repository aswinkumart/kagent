# MCP Server (Kubernetes-backed)

This is a minimal Model Context Protocol (MCP) server that stores model contexts in Kubernetes ConfigMaps.

It is intended as a simple, Kubernetes-native reference implementation you can run in-cluster (Kind, Minikube or cloud) and extend for your needs.

Features
- HTTP API to create, read, list, and delete model contexts
- Stores contexts as ConfigMaps in the `mcp` namespace with label `app=mcp-context`
- Works in-cluster (recommended) or via `KUBECONFIG`

Build & run (local)

Requirements: Go 1.20+, Docker (for container image), kubectl, kind (optional)

Build binary:

```bash
cd mcp-server
go build -o mcp-server ./
./mcp-server     # server will try in-cluster config, fallback to KUBECONFIG
```

Build image and load into kind (example):

```bash
# from repository root
docker build -t local/mcp-server:dev -f mcp-server/Dockerfile mcp-server
kind load docker-image local/mcp-server:dev --name kagent-dev
kubectl apply -f mcp-server/k8s/manifests.yaml
```

API
- POST /contexts
  - body: JSON {"name":"<name>", "payload": <any JSON object>} stores as ConfigMap `name` with data key `context`
- GET /contexts
  - lists contexts
- GET /contexts/{name}
  - returns the stored payload
- DELETE /contexts/{name}
  - deletes the ConfigMap

Example create:

```bash
curl -X POST http://<mcp-server-host>:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{"name":"example","payload":{"prompt":"hello"}}'
```

Notes & next steps
- Replace ConfigMap storage with a CRD if you require richer schema and versioning
- Add authentication, TLS, and RBAC beyond the Kubernetes RBAC used here
- Add observability (metrics, traces) and request validation

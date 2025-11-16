# kagent + MCP Server - Python Implementation

## Overview

Successfully created and deployed a complete Python-based Kubernetes-native MCP (Model Context Protocol) system with two components:

1. **MCP Server** - Flask-based HTTP API that stores model contexts as Kubernetes ConfigMaps
2. **kagent** - Python agent that registers with MCP server and polls for contexts

## Architecture

```
┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│                 │         │                  │         │                 │
│  kagent Pod     │◄────────┤   MCP Server     │◄────────┤  ConfigMaps     │
│  (Python)       │  HTTP   │   (Flask)        │  K8s    │  (Storage)      │
│                 │         │                  │  API    │                 │
└─────────────────┘         └──────────────────┘         └─────────────────┘
     │                              │
     │                              │
     └──── Polls every 30s ─────────┘
```

## Components

### MCP Server (`mcp-server/`)

**Files:**
- `server.py` - Flask application with Kubernetes client
- `requirements.txt` - Dependencies (flask, kubernetes)
- `Dockerfile` - Python 3.11 slim-based container
- `k8s/manifests.yaml` - Deployment, Service, RBAC

**Features:**
- REST API endpoints:
  - `POST /contexts` - Create context
  - `GET /contexts` - List all contexts
  - `GET /contexts/{name}` - Get specific context
  - `DELETE /contexts/{name}` - Delete context
  - `GET /healthz` - Health check
- Stores contexts as ConfigMaps with label `app=mcp-context`
- Handles in-cluster and kubeconfig authentication
- Graceful permission error handling

**Deployment:**
- Namespace: `mcp`
- ServiceAccount with RBAC for ConfigMap operations
- Service exposed on port 8080
- ReadinessProbe on `/healthz`

### kagent (`cmd/kagent/`)

**Files:**
- `agent.py` - Python agent application
- `requirements.txt` - Dependencies (requests)
- `Dockerfile` - Python 3.11 slim-based container (root level)
- `k8s/kagent-deploy.yaml` - Deployment and Service

**Features:**
- Registers itself as a context on startup
- Polls MCP server every 30 seconds
- HTTP endpoints:
  - `GET /healthz` - Health check
  - `GET /metrics` - Prometheus-style metrics
- Configurable via environment variables:
  - `MCP_SERVER_URL` - MCP server endpoint
  - `AGENT_NAME` - Unique agent identifier
  - `POLL_INTERVAL` - Polling frequency in seconds

**Deployment:**
- Namespace: `default`
- Service exposed on port 8081
- ReadinessProbe on `/healthz`

## Verified Functionality

✅ **MCP Server Running**
- Pod: `mcp-server-6985bf4b5f-jmtgs` (1/1 Running)
- Health check responds: `200 OK`

✅ **kagent Running**
- Pod: `kagent-675ddbb4d9-wlkss` (1/1 Running)
- Successfully registered with MCP server
- Polling every 30 seconds

✅ **Integration Test**
- Created test context: `test-python`
- kagent detected new context in next poll cycle
- Context stored as ConfigMap in `mcp` namespace

## Quick Start Commands

### View Pods
```bash
kubectl get pods -A
```

### Check Logs
```bash
# MCP Server
kubectl -n mcp logs -l app=mcp-server --tail=50

# kagent
kubectl logs -l app=kagent --tail=50
```

### Test API
```bash
# Port-forward MCP server
kubectl -n mcp port-forward svc/mcp-server 8080:8080 &

# Create context
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{"name":"my-context","payload":{"data":"example"}}'

# List contexts
curl http://localhost:8080/contexts | jq .

# Get specific context
curl http://localhost:8080/contexts/my-context | jq .

# Delete context
curl -X DELETE http://localhost:8080/contexts/my-context
```

### View ConfigMaps
```bash
kubectl -n mcp get configmaps -l app=mcp-context
kubectl -n mcp get configmap test-python -o yaml
```

## Cleanup

```bash
# Delete deployments
kubectl delete -f k8s/kagent-deploy.yaml
kubectl delete -f mcp-server/k8s/manifests.yaml

# Delete Kind cluster
kind delete cluster --name kagent-dev

# Remove images
docker image rm local/mcp-server:dev local/kagent:dev
```

## Next Steps

- Add authentication/authorization to MCP API
- Implement TLS/mTLS for secure communication
- Create Helm charts for easier deployment
- Add more sophisticated agent behaviors
- Implement CRD-based storage instead of ConfigMaps
- Add metrics/observability (Prometheus, Grafana)
- Create CI/CD pipelines for automated builds

## Files Created

```
kagent/
├── Dockerfile                      # kagent container
├── INSTALL.md                      # Installation guide
├── kind-config.yaml               # Kind cluster config
├── cmd/
│   └── kagent/
│       ├── agent.py               # kagent source
│       └── requirements.txt       # Python deps
├── k8s/
│   └── kagent-deploy.yaml        # kagent K8s manifests
└── mcp-server/
    ├── Dockerfile                 # MCP server container
    ├── server.py                  # MCP server source
    ├── requirements.txt           # Python deps
    ├── README.md                  # MCP server docs
    └── k8s/
        └── manifests.yaml        # MCP server K8s manifests
```

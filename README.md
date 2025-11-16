# kagent

A Kubernetes-based intelligent agent that processes natural language queries and executes GitHub operations using the Model Context Protocol (MCP).

## Features

- 🤖 **Natural Language Processing**: Ask questions in plain English using Ollama (Mistral, DeepSeek, Llama)
- 🔧 **GitHub Integration**: Execute GitHub API operations (list repos, get files, create issues, etc.)
- 🔄 **Model Context Protocol**: HTTP-based protocol for context management stored in Kubernetes ConfigMaps
- 🐳 **Kubernetes Native**: Fully containerized and deployable to any Kubernetes cluster
- 🔓 **Open Source**: Uses open-source LLMs (no API keys required)
- 🛡️ **Graceful Degradation**: Works without GitHub tokens for public repositories

## Architecture

```
User → MCP Server → kagent → Ollama/GitHub → Results
         (Flask)     (Python)   (Mistral)
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed system design.

## Quick Start

### Prerequisites

- Kubernetes cluster (or [Kind](https://kind.sigs.k8s.io/) for local development)
- Docker
- [Ollama](https://ollama.com/) (for natural language features)
- kubectl

### 1. Create Kind Cluster

```bash
kind create cluster --name kagent-dev --config - <<EOF
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
- role: control-plane
- role: worker
EOF
```

### 2. Deploy MCP Server

```bash
# Build and load MCP server image
cd mcp-server
docker build -t local/mcp-server:dev .
kind load docker-image local/mcp-server:dev --name kagent-dev

# Create namespace and deploy
kubectl create namespace mcp
kubectl apply -f k8s/mcp-rbac.yaml
kubectl apply -f k8s/mcp-server-deploy.yaml
```

### 3. Deploy kagent

```bash
# Build and load kagent image
docker build -t local/kagent:dev .
kind load docker-image local/kagent:dev --name kagent-dev

# Deploy
kubectl apply -f k8s/kagent-deploy.yaml
```

### 4. Setup Ollama (for NL queries)

```bash
# Install Ollama
brew install ollama

# Start server
ollama serve &

# Pull model
ollama pull mistral
```

### 5. Test It Out

```bash
# Port-forward MCP server
kubectl -n mcp port-forward svc/mcp-server 8080:8080 &

# Ask a natural language question
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "my-first-query",
    "payload": {
      "question": "list 5 kubernetes repositories"
    }
  }'

# Wait 30 seconds for processing
sleep 35

# Get result
curl http://localhost:8080/contexts/my-first-query-result | jq .
```

## Usage

### Natural Language Queries

Ask questions in plain English:

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "nl-query-1",
    "payload": {
      "question": "show me the README from kubernetes/kubernetes"
    }
  }'
```

See [NL_QUERY_USAGE.md](NL_QUERY_USAGE.md) for more examples.

### Direct GitHub Commands

Execute GitHub operations directly:

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-cmd-1",
    "payload": {
      "github_command": "list_repos",
      "params": {
        "owner": "kubernetes",
        "limit": 5
      }
    }
  }'
```

See [GITHUB_MCP_USAGE.md](GITHUB_MCP_USAGE.md) for all available commands.

## GitHub Token (Optional)

For private repositories and higher rate limits:

```bash
# Create GitHub Personal Access Token at:
# https://github.com/settings/tokens
# Required scopes: repo, read:org

# Create Kubernetes secret
kubectl create secret generic github-token \
  --from-literal=token=YOUR_TOKEN_HERE \
  --namespace=default

# Restart kagent
kubectl rollout restart deployment/kagent
```

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) - System design and components
- [NL_QUERY_USAGE.md](NL_QUERY_USAGE.md) - Natural language query examples
- [GITHUB_MCP_USAGE.md](GITHUB_MCP_USAGE.md) - GitHub command reference
- [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) - Current deployment status
- [INSTALL.md](INSTALL.md) - Detailed installation guide

## Components

### MCP Server
- **Technology**: Flask (Python)
- **Purpose**: HTTP API for Model Context Protocol
- **Storage**: Kubernetes ConfigMaps
- **Port**: 8080

### kagent
- **Technology**: Python 3.11
- **Purpose**: Process contexts and execute operations
- **Features**: GitHub API client, NLP processor
- **Polling Interval**: 30 seconds

### NLP Processor
- **Technology**: Ollama
- **Models**: Mistral, DeepSeek, Llama 3, etc.
- **Purpose**: Convert natural language to GitHub commands

## Environment Variables

### kagent

| Variable | Description | Default |
|----------|-------------|---------|
| `MCP_SERVER_URL` | MCP server endpoint | `http://mcp-server.mcp.svc.cluster.local:8080` |
| `AGENT_NAME` | Agent identifier | `kagent-1` |
| `POLL_INTERVAL` | Seconds between polls | `30` |
| `GITHUB_TOKEN` | GitHub Personal Access Token | (optional) |
| `OLLAMA_HOST` | Ollama server URL | `http://host.docker.internal:11434` |
| `OLLAMA_MODEL` | Model to use | `mistral` |

## Supported GitHub Operations

- `list_repos` - List organization/user repositories
- `get_file` - Get file content from repository
- `create_issue` - Create new issue
- `list_issues` - List repository issues
- `get_repo_info` - Get repository metadata
- `list_branches` - List repository branches
- `get_user_info` - Get user profile information

## Development

### Project Structure

```
kagent/
├── cmd/
│   └── kagent/
│       ├── agent.py            # Main agent logic
│       ├── github_mcp.py       # GitHub API client
│       ├── nlp_processor.py    # NLP query processor
│       └── requirements.txt    # Python dependencies
├── mcp-server/
│   ├── server.py              # MCP server implementation
│   ├── requirements.txt
│   └── Dockerfile
├── k8s/
│   ├── mcp-rbac.yaml          # RBAC for MCP server
│   ├── mcp-server-deploy.yaml # MCP deployment
│   └── kagent-deploy.yaml     # kagent deployment
├── Dockerfile                 # kagent Docker image
└── README.md
```

### Running Tests

```bash
# Check pod status
kubectl get pods -A

# View agent logs
kubectl logs -l app=kagent --tail=50

# View MCP server logs
kubectl -n mcp logs -l app=mcp-server --tail=50

# Check health endpoint
kubectl port-forward svc/kagent 8081:8081 &
curl http://localhost:8081/healthz
```

## Troubleshooting

### Agent not processing queries

Check logs:
```bash
kubectl logs -l app=kagent --tail=100
```

Verify Ollama is running:
```bash
curl http://localhost:11434/api/tags
```

### GitHub rate limits

Add a GitHub token to increase limits from 60/hr to 5000/hr.

### NLP not working

Ensure Ollama is installed and model is pulled:
```bash
ollama list
ollama pull mistral
```

## Security Considerations

⚠️ **Important**: 
- Never commit GitHub tokens or secrets to the repository
- Tokens should be stored as Kubernetes Secrets
- All credentials are loaded from environment variables
- MCP server API has no authentication (add for production use)

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) file for details

## Acknowledgments

- [Ollama](https://ollama.com/) - Local LLM inference
- [PyGithub](https://github.com/PyGithub/PyGithub) - GitHub API wrapper
- [Kind](https://kind.sigs.k8s.io/) - Kubernetes in Docker
- Inspired by the [Model Context Protocol](https://modelcontextprotocol.io/)

## Contact

For questions or support, please open an issue on GitHub.

---

**Made with ❤️ using open-source tools**

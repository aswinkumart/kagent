# kagent Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              User / Client                                   │
│                                                                              │
│  Creates contexts via HTTP API:                                             │
│  - GitHub commands (github_command field)                                   │
│  - Natural language queries (question field)                                │
└────────────────────────────────┬────────────────────────────────────────────┘
                                 │ HTTP POST
                                 │ /contexts
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           MCP Server (Flask)                                 │
│                         Namespace: mcp                                       │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  HTTP API Endpoints:                                                  │  │
│  │  • POST   /contexts        - Create new context                      │  │
│  │  • GET    /contexts        - List all contexts                       │  │
│  │  • GET    /contexts/{name} - Get specific context                    │  │
│  │  • DELETE /contexts/{name} - Delete context                          │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Storage Backend: Kubernetes ConfigMaps                              │  │
│  │  • Each context = 1 ConfigMap                                        │  │
│  │  • Label: app=mcp-context                                            │  │
│  │  • Data stored in 'payload' key as JSON                              │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────┬────────────────────────────────────────────┘
                                 │ HTTP GET
                                 │ /contexts (polling)
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            kagent (Python)                                   │
│                         Namespace: default                                   │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Main Loop (every 30 seconds):                                       │  │
│  │  1. Poll MCP server for all contexts                                 │  │
│  │  2. Skip contexts that already have -result counterparts             │  │
│  │  3. Detect context type:                                             │  │
│  │     • 'question' field → NL Query                                    │  │
│  │     • 'github_command' field → Direct GitHub Command                 │  │
│  │  4. Process and create result context                                │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  ┌─────────────────────────────────┬────────────────────────────────────┐  │
│  │   NLP Query Processor            │   GitHub MCP Client                │  │
│  │   (nlp_processor.py)             │   (github_mcp.py)                  │  │
│  │                                  │                                    │  │
│  │  • Uses Ollama/Mistral          │   • PyGithub library               │  │
│  │  • Parses natural language      │   • 7 GitHub operations:           │  │
│  │  • Returns 3 types:             │     - list_repos                   │  │
│  │    1. github_command            │     - get_file                     │  │
│  │    2. direct_answer             │     - create_issue                 │  │
│  │    3. clarification             │     - list_issues                  │  │
│  │                                  │     - get_repo_info                │  │
│  │                                  │     - list_branches                │  │
│  │                                  │     - get_user_info                │  │
│  └─────────────────────────────────┴────────────────────────────────────┘  │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Health/Metrics Server (HTTP :8081)                                  │  │
│  │  • GET /healthz  - Kubernetes readiness probe                        │  │
│  │  • GET /metrics  - Agent metrics                                     │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└─────────┬──────────────────────────────┬─────────────────────────────────────┘
          │                              │
          │ NLP Processing               │ GitHub API Calls
          ▼                              ▼
┌──────────────────────┐      ┌──────────────────────────────────────────────┐
│  Ollama Server       │      │          GitHub API                          │
│  (Mistral/DeepSeek)  │      │  https://api.github.com                      │
│                      │      │                                              │
│  Port: 11434         │      │  • Public repos (no token)                   │
│  Models:             │      │  • Private repos (with GITHUB_TOKEN)         │
│  • mistral (4GB)     │      │  • Rate limits: 60/hr (no auth)             │
│  • deepseek-coder    │      │                5000/hr (authenticated)       │
│  • llama3            │      │                                              │
└──────────────────────┘      └──────────────────────────────────────────────┘
```

---

## Request Flow Diagrams

### Flow 1: Natural Language Query

```
User                 MCP Server              kagent              Ollama         GitHub
 │                       │                     │                   │              │
 │ POST /contexts       │                     │                   │              │
 │ {question: "list     │                     │                   │              │
 │  kubernetes repos"}  │                     │                   │              │
 ├──────────────────────>│                     │                   │              │
 │                       │                     │                   │              │
 │                       │ Create ConfigMap    │                   │              │
 │                       │ "nl-query-1"        │                   │              │
 │                       │                     │                   │              │
 │ 201 Created          │                     │                   │              │
 │<──────────────────────┤                     │                   │              │
 │                       │                     │                   │              │
 │                       │                     │ [30s poll cycle]  │              │
 │                       │                     │                   │              │
 │                       │ GET /contexts       │                   │              │
 │                       │<────────────────────┤                   │              │
 │                       │                     │                   │              │
 │                       │ All contexts        │                   │              │
 │                       ├─────────────────────>│                   │              │
 │                       │                     │                   │              │
 │                       │                     │ Detect 'question' │              │
 │                       │                     │ field             │              │
 │                       │                     │                   │              │
 │                       │                     │ POST /api/chat    │              │
 │                       │                     │ {model: mistral,  │              │
 │                       │                     │  messages: [...]} │              │
 │                       │                     ├───────────────────>│              │
 │                       │                     │                   │              │
 │                       │                     │ {type: github_cmd,│              │
 │                       │                     │  command:         │              │
 │                       │                     │  list_repos,      │              │
 │                       │                     │  params: {...}}   │              │
 │                       │                     │<───────────────────┤              │
 │                       │                     │                   │              │
 │                       │                     │ GET /orgs/kubernetes/repos       │
 │                       │                     ├──────────────────────────────────>│
 │                       │                     │                   │              │
 │                       │                     │ [repo list]       │              │
 │                       │                     │<──────────────────────────────────┤
 │                       │                     │                   │              │
 │                       │ POST /contexts      │                   │              │
 │                       │ "nl-query-1-result" │                   │              │
 │                       │<────────────────────┤                   │              │
 │                       │                     │                   │              │
 │                       │ 201 Created         │                   │              │
 │                       ├─────────────────────>│                   │              │
 │                       │                     │                   │              │
 │ GET /contexts/       │                     │                   │              │
 │ nl-query-1-result    │                     │                   │              │
 ├──────────────────────>│                     │                   │              │
 │                       │                     │                   │              │
 │ {result: {...}}      │                     │                   │              │
 │<──────────────────────┤                     │                   │              │
```

### Flow 2: Direct GitHub Command

```
User                 MCP Server              kagent              GitHub
 │                       │                     │                   │
 │ POST /contexts       │                     │                   │
 │ {github_command:     │                     │                   │
 │  "get_file",         │                     │                   │
 │  params: {...}}      │                     │                   │
 ├──────────────────────>│                     │                   │
 │                       │                     │                   │
 │                       │ Create ConfigMap    │                   │
 │                       │                     │                   │
 │ 201 Created          │                     │                   │
 │<──────────────────────┤                     │                   │
 │                       │                     │                   │
 │                       │                     │ [30s poll cycle]  │
 │                       │                     │                   │
 │                       │ GET /contexts       │                   │
 │                       │<────────────────────┤                   │
 │                       │                     │                   │
 │                       │ All contexts        │                   │
 │                       ├─────────────────────>│                   │
 │                       │                     │                   │
 │                       │                     │ Detect            │
 │                       │                     │ 'github_command'  │
 │                       │                     │                   │
 │                       │                     │ GET /repos/{owner}/{repo}/contents/{path}
 │                       │                     ├───────────────────────────────────>│
 │                       │                     │                   │
 │                       │                     │ [file content]    │
 │                       │                     │<───────────────────────────────────┤
 │                       │                     │                   │
 │                       │ POST /contexts      │                   │
 │                       │ "{name}-result"     │                   │
 │                       │<────────────────────┤                   │
 │                       │                     │                   │
 │ GET /contexts/       │                     │                   │
 │ {name}-result        │                     │                   │
 ├──────────────────────>│                     │                   │
 │                       │                     │                   │
 │ {result: {...}}      │                     │                   │
 │<──────────────────────┤                     │                   │
```

---

## Component Details

### 1. MCP Server (Flask Python)

**Purpose**: Protocol server for Model Context Protocol  
**Location**: `mcp-server/server.py`  
**Port**: 8080  
**Storage**: Kubernetes ConfigMaps in `mcp` namespace  

**Key Operations**:
```python
# Create context
POST /contexts
Body: {
  "name": "context-1",
  "payload": {
    "github_command": "list_repos",
    "params": {"owner": "kubernetes"}
  }
}

# List all contexts
GET /contexts
Response: {
  "context-1": {...payload...},
  "context-2": {...payload...}
}

# Get specific context
GET /contexts/context-1
Response: {...payload...}

# Delete context
DELETE /contexts/context-1
```

---

### 2. kagent (Python Agent)

**Purpose**: Process contexts and execute GitHub operations  
**Location**: `cmd/kagent/agent.py`  
**Polling Interval**: 30 seconds  
**Health Port**: 8081  

**Main Loop**:
```python
while True:
    contexts = poll_contexts()  # GET /contexts from MCP
    
    for name, payload in contexts.items():
        # Skip if result already exists
        if f"{name}-result" in contexts:
            continue
        
        # Route based on context type
        if 'question' in payload:
            process_nl_query(name, payload)
        elif 'github_command' in payload:
            process_github_command(name, payload)
    
    sleep(30)
```

**Environment Variables**:
- `MCP_SERVER_URL`: MCP server endpoint (default: http://mcp-server.mcp.svc.cluster.local:8080)
- `AGENT_NAME`: Agent identifier (default: kagent-1)
- `POLL_INTERVAL`: Seconds between polls (default: 30)
- `GITHUB_TOKEN`: GitHub PAT for API auth (optional)
- `OLLAMA_HOST`: Ollama server URL (default: http://host.docker.internal:11434)
- `OLLAMA_MODEL`: Model name (default: mistral)

---

### 3. NLP Query Processor

**Purpose**: Convert natural language to GitHub commands  
**Location**: `cmd/kagent/nlp_processor.py`  
**LLM Backend**: Ollama (Mistral, DeepSeek, Llama, etc.)  

**Process Flow**:
```python
def process_query(question: str) -> dict:
    # 1. Build prompt with GitHub command schema
    prompt = f"""
    Parse this question into a GitHub command:
    Question: {question}
    
    Available commands: list_repos, get_file, create_issue...
    
    Return JSON with:
    - type: github_command | direct_answer | clarification
    - command: (if github_command)
    - params: (if github_command)
    - answer: (if direct_answer)
    """
    
    # 2. Call Ollama
    response = ollama.chat(
        model='mistral',
        messages=[{'role': 'user', 'content': prompt}],
        format='json'
    )
    
    # 3. Parse response
    return json.loads(response['message']['content'])
```

**Response Types**:

1. **GitHub Command** (maps to API call):
```json
{
  "type": "github_command",
  "command": "list_repos",
  "params": {
    "owner": "kubernetes",
    "limit": 5
  }
}
```

2. **Direct Answer** (no API call needed):
```json
{
  "type": "direct_answer",
  "answer": "Git is a distributed version control system..."
}
```

3. **Clarification** (need more info):
```json
{
  "type": "clarification",
  "clarification": "Which repository would you like to see?"
}
```

---

### 4. GitHub MCP Client

**Purpose**: Execute GitHub API operations  
**Location**: `cmd/kagent/github_mcp.py`  
**Library**: PyGithub  

**Supported Commands**:

| Command | Parameters | Description |
|---------|-----------|-------------|
| `list_repos` | `owner`, `limit` | List organization/user repos |
| `get_file` | `repo`, `path`, `branch` | Get file content from repo |
| `create_issue` | `repo`, `title`, `body`, `labels` | Create new issue |
| `list_issues` | `repo`, `state`, `limit` | List repository issues |
| `get_repo_info` | `repo` | Get repository metadata |
| `list_branches` | `repo`, `limit` | List repository branches |
| `get_user_info` | `username` | Get user profile |

**Example**:
```python
result = github_client.execute_command('get_file', {
    'repo': 'kubernetes/kubernetes',
    'path': 'README.md',
    'branch': 'master'
})

# Returns:
{
    'status': 'success',
    'data': {
        'name': 'README.md',
        'content': '# Kubernetes...',
        'size': 4387,
        'sha': '99925863...'
    }
}
```

---

## Data Flow Examples

### Example 1: Natural Language Query

**Input**:
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "my-query",
    "payload": {
      "question": "show me the kubernetes README"
    }
  }'
```

**Storage** (ConfigMap in K8s):
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-query
  namespace: mcp
  labels:
    app: mcp-context
data:
  payload: |
    {
      "question": "show me the kubernetes README"
    }
```

**Processing**:
1. Agent polls, finds `my-query` context
2. Detects `question` field
3. Sends to Ollama: "Parse: show me the kubernetes README"
4. Ollama returns: `{type: github_command, command: get_file, params: {repo: kubernetes/kubernetes, path: README.md}}`
5. Agent calls GitHub API: `GET /repos/kubernetes/kubernetes/contents/README.md`
6. GitHub returns file content
7. Agent creates `my-query-result` context

**Result**:
```json
{
  "original_context": "my-query",
  "question": "show me the kubernetes README",
  "timestamp": "2025-11-16T19:23:21Z",
  "result": {
    "status": "success",
    "data": {
      "name": "README.md",
      "content": "# Kubernetes (K8s)\n\n...",
      "size": 4387
    }
  }
}
```

---

### Example 2: Direct GitHub Command

**Input**:
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "list-k8s",
    "payload": {
      "github_command": "list_repos",
      "params": {
        "owner": "kubernetes",
        "limit": 5
      }
    }
  }'
```

**Processing**:
1. Agent polls, finds `list-k8s` context
2. Detects `github_command` field (skips NLP)
3. Calls GitHub API directly: `GET /orgs/kubernetes/repos`
4. Creates `list-k8s-result` context

**Result**:
```json
{
  "original_context": "list-k8s",
  "command": "list_repos",
  "timestamp": "2025-11-16T19:23:21Z",
  "result": {
    "status": "success",
    "data": {
      "count": 5,
      "repositories": [
        {
          "name": "kubernetes",
          "stars": 108000,
          "description": "Production-Grade Container Scheduling..."
        }
      ]
    }
  }
}
```

---

## Deployment Architecture

```
Kind Cluster (kagent-dev)
├── Namespace: mcp
│   ├── Deployment: mcp-server (1 replica)
│   │   └── Pod: mcp-server-xxx
│   │       ├── Image: local/mcp-server:dev
│   │       ├── Port: 8080
│   │       └── ServiceAccount: mcp-server (RBAC for ConfigMaps)
│   │
│   ├── Service: mcp-server
│   │   └── ClusterIP: mcp-server.mcp.svc.cluster.local:8080
│   │
│   └── ConfigMaps (dynamic, managed by MCP server)
│       ├── agent-kagent-1 (agent registration)
│       ├── nl-query-1 (user context)
│       ├── nl-query-1-result (agent result)
│       └── ... (more contexts)
│
└── Namespace: default
    ├── Deployment: kagent (1 replica)
    │   └── Pod: kagent-xxx
    │       ├── Image: local/kagent:dev
    │       ├── Port: 8081 (health)
    │       ├── Env: MCP_SERVER_URL, OLLAMA_HOST, OLLAMA_MODEL
    │       └── Secret: github-token (optional)
    │
    └── Service: kagent
        └── ClusterIP: kagent.default.svc.cluster.local:8081
```

**External Dependencies**:
- **Ollama**: Runs on host Mac at `http://host.docker.internal:11434`
- **GitHub API**: `https://api.github.com` (public internet)

---

## State Management

### Context Lifecycle

```
Created → Processing → Completed
   │          │            │
   │          │            └─> {name}-result exists
   │          │
   │          └─> Agent actively processing
   │
   └─> Initial user-created context
```

**Context States**:

| State | Indicator | Description |
|-------|-----------|-------------|
| **Pending** | Context exists, no `-result` | Waiting for agent to process |
| **Processing** | Logged by agent | Agent currently executing |
| **Completed** | `-result` context exists | Processing done, result available |
| **Skipped** | Logged as "Skipping" | Already has result, won't reprocess |

**Example Timeline**:
```
T+0s:  User creates "my-query"
       State: Pending

T+15s: Agent polls (first cycle)
       State: Pending (not picked up yet)

T+30s: Agent polls (second cycle)
       Detects "my-query", starts processing
       State: Processing

T+33s: GitHub API returns data
       Creates "my-query-result"
       State: Completed

T+60s: Agent polls (third cycle)
       Sees "my-query-result" exists
       State: Skipped
```

---

## Error Handling

### 1. GitHub API Errors

```python
try:
    result = github_client.execute_command(command, params)
except GithubException as e:
    result = {
        'status': 'error',
        'error': str(e)  # e.g., "404 Not Found", "Rate limit exceeded"
    }
```

**Common Errors**:
- `404 Not Found`: Repository/file doesn't exist
- `403 Rate limit exceeded`: Hit GitHub API limits
- `401 Unauthorized`: Invalid token or no access

### 2. Ollama Errors

```python
try:
    response = ollama.chat(...)
except Exception as e:
    # Graceful degradation
    nlp_processor.enabled = False
    logger.warning("NLP disabled - Ollama not available")
```

### 3. MCP Server Errors

```python
# 409 Conflict: Context already exists
POST /contexts {"name": "test-1"}
→ {"error": "configmaps 'test-1' already exists"}

# 404 Not Found: Context doesn't exist
GET /contexts/missing
→ {"error": "Context not found"}
```

---

## Performance Characteristics

| Metric | Value | Notes |
|--------|-------|-------|
| **Poll Interval** | 30s | Configurable via `POLL_INTERVAL` |
| **NL Query Time** | 2-5s | Ollama processing + GitHub API |
| **Direct Command Time** | 0.5-2s | GitHub API only |
| **Concurrent Processing** | Sequential | One context at a time in loop |
| **GitHub Rate Limit** | 60/hr (no auth)<br>5000/hr (with token) | Per IP/token |
| **Ollama Throughput** | ~10 tokens/sec | Model-dependent |
| **Storage Scalability** | 1MB/ConfigMap | Kubernetes limit |

---

## Security Considerations

1. **GitHub Token**: Stored as Kubernetes Secret, mounted as env var
2. **RBAC**: MCP server has limited permissions (ConfigMap CRUD in `mcp` namespace)
3. **Network**: All traffic internal to cluster except GitHub API and Ollama
4. **No Authentication**: MCP server API is open (add auth for production)
5. **Input Validation**: Limited validation on user queries (add sanitization)

---

## Monitoring & Observability

### Logs

```bash
# MCP Server logs
kubectl -n mcp logs -l app=mcp-server --tail=100

# Agent logs
kubectl logs -l app=kagent --tail=100

# Real-time monitoring
kubectl logs -l app=kagent -f
```

### Metrics Endpoint

```bash
curl http://kagent:8081/metrics

# Output:
kagent_info{agent_name="kagent-1",mcp_server="http://..."} 1
```

### Health Checks

```bash
# Agent health
curl http://kagent:8081/healthz
→ ok

# MCP Server health
curl http://mcp-server.mcp:8080/contexts
→ {...}
```

---

## Extensibility Points

### 1. Add New GitHub Commands

Edit `cmd/kagent/github_mcp.py`:
```python
def execute_command(self, command, params):
    if command == 'new_operation':
        return self._new_operation(params)
```

### 2. Add New MCP Backends

Replace ConfigMap storage with:
- Redis
- PostgreSQL
- etcd
- Custom API

### 3. Add More LLM Providers

Edit `cmd/kagent/nlp_processor.py`:
```python
class NLPQueryProcessor:
    def __init__(self, provider='ollama'):
        if provider == 'openai':
            self.client = OpenAI()
        elif provider == 'anthropic':
            self.client = Anthropic()
```

### 4. Multi-Agent Support

Deploy multiple kagent instances:
```yaml
spec:
  replicas: 3  # Multiple agents polling same MCP server
```

Add agent affinity to contexts:
```json
{
  "name": "task-1",
  "payload": {
    "assigned_to": "kagent-2",
    "github_command": "..."
  }
}
```

---

## Comparison with Alternatives

| Feature | kagent | GitHub Actions | Cloud Functions |
|---------|--------|----------------|-----------------|
| **Trigger** | Poll-based | Event-based | HTTP request |
| **Natural Language** | ✅ Yes | ❌ No | ❌ No |
| **State Management** | ConfigMaps | Workflow state | External DB |
| **Latency** | 30s (poll interval) | <1s (event) | <1s (HTTP) |
| **GitHub Integration** | Direct API | Native | API client |
| **Self-hosted** | ✅ Yes | Optional | Cloud-only |
| **Cost** | Free (self-hosted) | Free tier | Pay-per-invoke |

---

## Future Enhancements

1. **WebSocket Support**: Real-time updates instead of polling
2. **Result Caching**: Avoid reprocessing identical queries
3. **Multi-step Workflows**: Chain multiple GitHub commands
4. **Conversation Memory**: Track context across multiple queries
5. **Fine-tuned Models**: Custom Ollama models for GitHub domain
6. **Authentication**: Secure MCP API with API keys
7. **Horizontal Scaling**: Distributed agent pool with work queue
8. **Web UI**: Dashboard for creating contexts and viewing results

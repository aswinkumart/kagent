# Natural Language Queries with kagent

## Overview

kagent now supports natural language queries using **Ollama** with open-source models like **Mistral**, **DeepSeek**, **Llama 3**, and others. No API keys required!

## Architecture

```
User Question (NL) → MCP Context → kagent → Ollama (Mistral/DeepSeek) → GitHub Command OR Direct Answer → Result
```

## Setup Ollama

### 1. Install Ollama

**macOS/Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**macOS (Homebrew):**
```bash
brew install ollama
```

**Start Ollama:**
```bash
ollama serve
```

### 2. Pull a Model

**Mistral (recommended - balanced performance):**
```bash
ollama pull mistral
```

**DeepSeek Coder (great for code):**
```bash
ollama pull deepseek-coder
```

**Llama 3 (high quality):**
```bash
ollama pull llama3
```

**Other options:**
```bash
ollama list  # see installed models
ollama pull qwen2.5  # Chinese-friendly model
ollama pull gemma2   # Google's Gemma
```

### 3. Verify Ollama is Running

```bash
curl http://localhost:11434/api/tags
```

Should return a list of available models.

## Deploy to Kubernetes

### Option 1: Run Ollama Locally (Simple)

Run Ollama on your Mac and kagent will connect to `http://host.docker.internal:11434`:

```bash
# Start Ollama
ollama serve &

# Pull model
ollama pull mistral

# Update kagent deployment to point to host
kubectl set env deployment/kagent OLLAMA_HOST=http://host.docker.internal:11434
kubectl set env deployment/kagent OLLAMA_MODEL=mistral
```

### Option 2: Run Ollama in Kubernetes (Production)

Deploy Ollama as a service in the cluster:

```yaml
# ollama-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ollama
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: ollama
  template:
    metadata:
      labels:
        app: ollama
    spec:
      containers:
      - name: ollama
        image: ollama/ollama:latest
        ports:
        - containerPort: 11434
        env:
        - name: OLLAMA_MODELS
          value: /models
        volumeMounts:
        - name: models
          mountPath: /models
      volumes:
      - name: models
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: ollama
  namespace: default
spec:
  selector:
    app: ollama
  ports:
  - port: 11434
    targetPort: 11434
```

Deploy and pull model:

```bash
kubectl apply -f ollama-deployment.yaml

# Wait for pod to be ready
kubectl wait --for=condition=ready pod -l app=ollama

# Pull model inside pod
kubectl exec -it deployment/ollama -- ollama pull mistral

# Configure kagent to use in-cluster Ollama
kubectl set env deployment/kagent OLLAMA_HOST=http://ollama:11434
kubectl set env deployment/kagent OLLAMA_MODEL=mistral

# Restart kagent
kubectl rollout restart deployment/kagent
```

## Usage Examples

### Ask a Question in Natural Language

**Port-forward MCP server (if not already):**
```bash
kubectl -n mcp port-forward svc/mcp-server 8080:8080 &
```

### Example 1: List Repositories

**Question:**
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "q-list-k8s-repos",
    "payload": {
      "question": "list kubernetes repositories"
    }
  }'
```

**Wait 30 seconds, then get result:**
```bash
sleep 35
curl http://localhost:8080/contexts/q-list-k8s-repos-result | jq .
```

**Expected:** The LLM will convert this to a `list_repos` command and execute it.

### Example 2: Get File Content

**Question:**
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "q-get-readme",
    "payload": {
      "question": "show me the README from kubernetes/kubernetes repository"
    }
  }'
```

**Result:**
```bash
curl http://localhost:8080/contexts/q-get-readme-result | jq .
```

### Example 3: Direct Answer (No GitHub API call)

**Question:**
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "q-what-is-git",
    "payload": {
      "question": "what is git?"
    }
  }'
```

**Result:** The LLM will answer directly without calling GitHub API.

### Example 4: Get Repository Info

**Question:**
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "q-repo-info",
    "payload": {
      "question": "tell me about the pytorch repository"
    }
  }'
```

### Example 5: List Issues

**Question:**
```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "q-list-issues",
    "payload": {
      "question": "show me open issues in kubernetes/kubernetes"
    }
  }'
```

## Response Types

### 1. GitHub Command Execution

When the LLM maps your question to a GitHub command:

```json
{
  "original_context": "q-list-k8s-repos",
  "question": "list kubernetes repositories",
  "timestamp": "2025-11-16T...",
  "result": {
    "status": "success",
    "data": {
      "count": 10,
      "repositories": [...]
    }
  }
}
```

### 2. Direct Answer

When the LLM answers directly:

```json
{
  "original_context": "q-what-is-git",
  "question": "what is git?",
  "timestamp": "2025-11-16T...",
  "result": {
    "status": "success",
    "type": "direct_answer",
    "answer": "Git is a distributed version control system...",
    "model_used": "mistral"
  }
}
```

### 3. Clarification Needed

When the LLM needs more information:

```json
{
  "original_context": "q-show-code",
  "question": "show me the code",
  "timestamp": "2025-11-16T...",
  "result": {
    "status": "success",
    "type": "clarification",
    "clarification": "Which repository and file would you like to see?",
    "model_used": "mistral"
  }
}
```

## Configuration

kagent supports these environment variables:

```yaml
env:
- name: OLLAMA_HOST
  value: "http://localhost:11434"  # or http://ollama:11434 for in-cluster
- name: OLLAMA_MODEL
  value: "mistral"  # or deepseek-coder, llama3, etc.
```

## Recommended Models

| Model | Size | Best For | Pull Command |
|-------|------|----------|--------------|
| **mistral** | 4GB | General purpose, balanced | `ollama pull mistral` |
| **deepseek-coder** | 7GB | Code understanding | `ollama pull deepseek-coder` |
| **llama3** | 5GB | High quality responses | `ollama pull llama3` |
| **qwen2.5** | 4GB | Multilingual | `ollama pull qwen2.5` |
| **gemma2** | 3GB | Fast, efficient | `ollama pull gemma2` |

## Check Agent Capabilities

```bash
curl http://localhost:8080/contexts/agent-kagent-1 | jq '.capabilities'
```

Expected output:

```json
{
  "github": true,
  "nlp": true
}
```

## Troubleshooting

### NLP not enabled

**Check logs:**
```bash
kubectl logs -l app=kagent --tail=20
```

**Look for:**
```
NLP query processor initialized with mistral
```

**If disabled:**
- Verify Ollama is running: `curl http://OLLAMA_HOST/api/tags`
- Check model is pulled: `ollama list`
- Verify OLLAMA_HOST env variable is correct

### Slow responses

- Use smaller models (gemma2, mistral)
- Increase Ollama resources if running in K8s
- Check Ollama logs: `kubectl logs -l app=ollama`

### Model not found

```bash
# List available models
ollama list

# Pull missing model
ollama pull mistral
```

## Performance Tips

1. **Use GPU** (if available): Ollama will automatically use GPU
2. **Smaller models**: gemma2 or mistral for faster responses
3. **Local Ollama**: Run on host machine for better performance in dev
4. **Persistent storage**: Use PersistentVolume for Ollama models in production

## Next Steps

- Try different models to compare quality
- Add conversation history for context
- Implement multi-turn conversations
- Add rate limiting for production use
- Create a web UI for easier interaction

## Resources

- Ollama: https://ollama.com
- Model library: https://ollama.com/library
- Mistral: https://mistral.ai
- DeepSeek: https://github.com/deepseek-ai

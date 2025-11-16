# GitHub MCP Integration - Testing Examples

## Overview

kagent now includes GitHub MCP tools that can execute GitHub operations via MCP contexts.

## Supported GitHub Commands

1. **list_repos** - List repositories for a user/org
2. **get_file** - Get file contents from a repository
3. **create_issue** - Create an issue in a repository
4. **list_issues** - List issues in a repository
5. **get_repo_info** - Get repository information
6. **list_branches** - List branches in a repository
7. **get_user_info** - Get GitHub user information

## Setup GitHub Token (Optional)

If you want to test with actual GitHub API calls, create a GitHub token:

```bash
# Create a GitHub Personal Access Token at https://github.com/settings/tokens
# Required scopes: repo, read:user

# Create Kubernetes secret
kubectl create secret generic github-token \
  --from-literal=token=YOUR_GITHUB_TOKEN \
  --namespace=default

# Restart kagent to pick up the token
kubectl rollout restart deployment/kagent
```

## Test GitHub Commands via MCP Contexts

### Example 1: List Public Repositories

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-list-repos",
    "payload": {
      "github_command": "list_repos",
      "params": {
        "owner": "kubernetes",
        "limit": 5
      }
    }
  }'
```

Wait 30 seconds for kagent to poll, then check the result:

```bash
curl http://localhost:8080/contexts/github-list-repos-result | jq .
```

### Example 2: Get File Content

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-get-readme",
    "payload": {
      "github_command": "get_file",
      "params": {
        "repo": "kubernetes/kubernetes",
        "path": "README.md",
        "branch": "master"
      }
    }
  }'
```

Result:

```bash
curl http://localhost:8080/contexts/github-get-readme-result | jq .
```

### Example 3: Get Repository Info

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-repo-info",
    "payload": {
      "github_command": "get_repo_info",
      "params": {
        "repo": "kubernetes/kubernetes"
      }
    }
  }'
```

### Example 4: List Issues (requires auth token)

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-list-issues",
    "payload": {
      "github_command": "list_issues",
      "params": {
        "repo": "kubernetes/kubernetes",
        "state": "open",
        "limit": 5
      }
    }
  }'
```

### Example 5: Get User Info

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-user-info",
    "payload": {
      "github_command": "get_user_info",
      "params": {
        "username": "torvalds"
      }
    }
  }'
```

### Example 6: Create Issue (requires auth token and write permissions)

```bash
curl -X POST http://localhost:8080/contexts \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "github-create-issue",
    "payload": {
      "github_command": "create_issue",
      "params": {
        "repo": "your-username/your-repo",
        "title": "Test issue from kagent",
        "body": "This issue was created via kagent MCP integration",
        "labels": ["automation", "test"]
      }
    }
  }'
```

## How It Works

1. You create a context in the MCP server with a `github_command` field
2. kagent polls the MCP server every 30 seconds
3. When kagent sees a context with `github_command`, it executes the GitHub operation
4. kagent creates a new context with suffix `-result` containing the response
5. You can retrieve the result from the MCP server

## Result Format

All GitHub command results follow this format:

```json
{
  "original_context": "github-list-repos",
  "command": "list_repos",
  "timestamp": "2025-11-16T18:40:00.000000Z",
  "result": {
    "status": "success",
    "data": {
      // Command-specific data
    }
  }
}
```

Or on error:

```json
{
  "original_context": "github-bad-command",
  "command": "unknown",
  "timestamp": "2025-11-16T18:40:00.000000Z",
  "result": {
    "status": "error",
    "error": "Error message"
  }
}
```

## Viewing All Contexts

```bash
# List all contexts
curl http://localhost:8080/contexts | jq 'keys'

# Get specific result
curl http://localhost:8080/contexts/github-list-repos-result | jq .

# View as ConfigMap
kubectl -n mcp get configmap github-list-repos-result -o yaml
```

## Cleanup Test Contexts

```bash
# Delete a specific context
curl -X DELETE http://localhost:8080/contexts/github-list-repos
curl -X DELETE http://localhost:8080/contexts/github-list-repos-result

# Or via kubectl
kubectl -n mcp delete configmap github-list-repos
```

## Agent Capabilities

Check what capabilities the agent has:

```bash
curl http://localhost:8080/contexts/agent-kagent-1 | jq '.capabilities'
```

Expected output (without GitHub token):

```json
{
  "github": false
}
```

With GitHub token configured:

```json
{
  "github": true
}
```

## Next Steps

- Add more GitHub operations (pull requests, commits, etc.)
- Implement webhook support for real-time GitHub events
- Add rate limiting and error handling
- Create a CLI tool for easier GitHub command submission
- Build a web UI for monitoring GitHub operations

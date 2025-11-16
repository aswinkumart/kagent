# GitHub Token Secret Configuration
# 
# Before applying the kagent deployment, create a Secret with your GitHub Personal Access Token:
#
# 1. Create a GitHub Personal Access Token at: https://github.com/settings/tokens
#    Required scopes: repo, read:user, read:org
#
# 2. Create the secret (replace YOUR_GITHUB_TOKEN with your actual token):
#
#    kubectl create secret generic github-token \
#      --from-literal=token=YOUR_GITHUB_TOKEN \
#      --namespace=default
#
# 3. Verify the secret was created:
#
#    kubectl get secret github-token -n default
#
# Alternative: Create from YAML (encode token in base64 first)
#
# apiVersion: v1
# kind: Secret
# metadata:
#   name: github-token
#   namespace: default
# type: Opaque
# data:
#   token: <base64-encoded-token>
#
# To base64 encode your token:
#   echo -n 'YOUR_GITHUB_TOKEN' | base64

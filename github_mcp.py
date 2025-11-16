#!/usr/bin/env python3
"""
GitHub MCP Tools - Model Context Protocol tools for GitHub operations
"""

import os
import logging
from typing import Optional, Dict, List, Any
from github import Github, GithubException

logger = logging.getLogger(__name__)


class GitHubMCPClient:
    """GitHub client for MCP operations"""
    
    def __init__(self, token: Optional[str] = None):
        """
        Initialize GitHub client
        
        Args:
            token: GitHub personal access token (falls back to GITHUB_TOKEN env var)
        """
        self.token = token or os.getenv('GITHUB_TOKEN')
        if not self.token:
            logger.warning("No GitHub token provided - operations will be limited")
            self.client = Github()
        else:
            self.client = Github(self.token)
        
        try:
            self.user = self.client.get_user()
            logger.info(f"GitHub client initialized for user: {self.user.login}")
        except GithubException as e:
            logger.error(f"Failed to authenticate with GitHub: {e}")
            self.user = None
    
    def execute_command(self, command: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a GitHub command based on MCP context
        
        Args:
            command: Command to execute (list_repos, get_file, create_issue, etc.)
            params: Command parameters
            
        Returns:
            Result dictionary with status and data/error
        """
        try:
            if command == 'list_repos':
                return self.list_repositories(params)
            elif command == 'get_file':
                return self.get_file_content(params)
            elif command == 'create_issue':
                return self.create_issue(params)
            elif command == 'list_issues':
                return self.list_issues(params)
            elif command == 'get_repo_info':
                return self.get_repo_info(params)
            elif command == 'list_branches':
                return self.list_branches(params)
            elif command == 'get_user_info':
                return self.get_user_info(params)
            else:
                return {
                    'status': 'error',
                    'error': f'Unknown command: {command}'
                }
        except Exception as e:
            logger.error(f"Error executing command {command}: {e}")
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def list_repositories(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List repositories for a user or organization"""
        owner = params.get('owner')
        repo_type = params.get('type', 'all')  # all, owner, member
        limit = params.get('limit', 10)
        
        try:
            if owner:
                user = self.client.get_user(owner)
                repos = user.get_repos(type=repo_type)
            else:
                repos = self.user.get_repos(type=repo_type)
            
            repo_list = []
            for i, repo in enumerate(repos):
                if i >= limit:
                    break
                repo_list.append({
                    'name': repo.name,
                    'full_name': repo.full_name,
                    'description': repo.description,
                    'url': repo.html_url,
                    'stars': repo.stargazers_count,
                    'language': repo.language,
                    'private': repo.private
                })
            
            return {
                'status': 'success',
                'data': {
                    'count': len(repo_list),
                    'repositories': repo_list
                }
            }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}
    
    def get_file_content(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get contents of a file from a repository"""
        repo_name = params.get('repo')
        file_path = params.get('path')
        branch = params.get('branch', 'main')
        
        if not repo_name or not file_path:
            return {'status': 'error', 'error': 'repo and path required'}
        
        try:
            repo = self.client.get_repo(repo_name)
            content = repo.get_contents(file_path, ref=branch)
            
            if isinstance(content, list):
                # Directory listing
                return {
                    'status': 'success',
                    'data': {
                        'type': 'directory',
                        'items': [{'name': item.name, 'type': item.type} for item in content]
                    }
                }
            else:
                # File content
                return {
                    'status': 'success',
                    'data': {
                        'type': 'file',
                        'name': content.name,
                        'path': content.path,
                        'size': content.size,
                        'content': content.decoded_content.decode('utf-8'),
                        'sha': content.sha
                    }
                }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}
    
    def create_issue(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Create an issue in a repository"""
        repo_name = params.get('repo')
        title = params.get('title')
        body = params.get('body', '')
        labels = params.get('labels', [])
        
        if not repo_name or not title:
            return {'status': 'error', 'error': 'repo and title required'}
        
        try:
            repo = self.client.get_repo(repo_name)
            issue = repo.create_issue(title=title, body=body, labels=labels)
            
            return {
                'status': 'success',
                'data': {
                    'number': issue.number,
                    'title': issue.title,
                    'url': issue.html_url,
                    'state': issue.state
                }
            }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}
    
    def list_issues(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List issues in a repository"""
        repo_name = params.get('repo')
        state = params.get('state', 'open')  # open, closed, all
        limit = params.get('limit', 10)
        
        if not repo_name:
            return {'status': 'error', 'error': 'repo required'}
        
        try:
            repo = self.client.get_repo(repo_name)
            issues = repo.get_issues(state=state)
            
            issue_list = []
            for i, issue in enumerate(issues):
                if i >= limit:
                    break
                issue_list.append({
                    'number': issue.number,
                    'title': issue.title,
                    'state': issue.state,
                    'url': issue.html_url,
                    'created_at': issue.created_at.isoformat(),
                    'user': issue.user.login
                })
            
            return {
                'status': 'success',
                'data': {
                    'count': len(issue_list),
                    'issues': issue_list
                }
            }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}
    
    def get_repo_info(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get detailed information about a repository"""
        repo_name = params.get('repo')
        
        if not repo_name:
            return {'status': 'error', 'error': 'repo required'}
        
        try:
            repo = self.client.get_repo(repo_name)
            
            return {
                'status': 'success',
                'data': {
                    'name': repo.name,
                    'full_name': repo.full_name,
                    'description': repo.description,
                    'url': repo.html_url,
                    'stars': repo.stargazers_count,
                    'forks': repo.forks_count,
                    'watchers': repo.watchers_count,
                    'language': repo.language,
                    'default_branch': repo.default_branch,
                    'created_at': repo.created_at.isoformat(),
                    'updated_at': repo.updated_at.isoformat(),
                    'private': repo.private,
                    'owner': repo.owner.login
                }
            }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}
    
    def list_branches(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List branches in a repository"""
        repo_name = params.get('repo')
        limit = params.get('limit', 10)
        
        if not repo_name:
            return {'status': 'error', 'error': 'repo required'}
        
        try:
            repo = self.client.get_repo(repo_name)
            branches = repo.get_branches()
            
            branch_list = []
            for i, branch in enumerate(branches):
                if i >= limit:
                    break
                branch_list.append({
                    'name': branch.name,
                    'protected': branch.protected,
                    'sha': branch.commit.sha
                })
            
            return {
                'status': 'success',
                'data': {
                    'count': len(branch_list),
                    'branches': branch_list
                }
            }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}
    
    def get_user_info(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get information about a GitHub user"""
        username = params.get('username')
        
        try:
            if username:
                user = self.client.get_user(username)
            else:
                user = self.user
            
            return {
                'status': 'success',
                'data': {
                    'login': user.login,
                    'name': user.name,
                    'email': user.email,
                    'bio': user.bio,
                    'company': user.company,
                    'location': user.location,
                    'public_repos': user.public_repos,
                    'followers': user.followers,
                    'following': user.following,
                    'created_at': user.created_at.isoformat(),
                    'url': user.html_url
                }
            }
        except GithubException as e:
            return {'status': 'error', 'error': str(e)}

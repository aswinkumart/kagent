#!/usr/bin/env python3
"""
NLP Query Processor - Converts natural language to GitHub commands using Ollama
"""

import os
import json
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    logger.warning("Ollama package not available - NLP features disabled")


class NLPQueryProcessor:
    """Process natural language queries and convert to GitHub commands using open-source LLMs"""
    
    def __init__(self, ollama_host: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize NLP processor with Ollama
        
        Args:
            ollama_host: Ollama server URL (defaults to OLLAMA_HOST env or http://localhost:11434)
            model: Model to use (defaults to OLLAMA_MODEL env or 'mistral')
        """
        self.ollama_host = ollama_host or os.getenv('OLLAMA_HOST', 'http://localhost:11434')
        self.model = model or os.getenv('OLLAMA_MODEL', 'mistral')
        self.enabled = False
        
        if not OLLAMA_AVAILABLE:
            logger.warning("Ollama not installed - install with: pip install ollama")
            return
        
        try:
            # Initialize Ollama client
            self.client = ollama.Client(host=self.ollama_host)
            
            # Check if model is available
            try:
                models = self.client.list()
                model_names = [m['name'] for m in models.get('models', [])]
                
                if not any(self.model in name for name in model_names):
                    logger.warning(f"Model '{self.model}' not found. Available models: {model_names}")
                    logger.info(f"Pull model with: ollama pull {self.model}")
                    # Try to proceed anyway in case model name is partial match
                
                self.enabled = True
                logger.info(f"NLP query processor initialized with Ollama (host: {self.ollama_host}, model: {self.model})")
            except Exception as e:
                logger.warning(f"Could not verify Ollama models: {e}")
                logger.info("Proceeding with assumption that model exists")
                self.enabled = True
                
        except Exception as e:
            logger.error(f"Failed to initialize Ollama client: {e}")
            logger.info(f"Make sure Ollama is running: ollama serve")
    
    def process_query(self, query: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Process a natural language query
        
        Args:
            query: Natural language question
            context: Optional context for the query
            
        Returns:
            Result with answer or GitHub command
        """
        if not self.enabled:
            return {
                'status': 'error',
                'error': 'NLP processor not enabled (Ollama not available or not running)'
            }
        
        try:
            # Build prompt to convert NL to GitHub command or answer directly
            system_prompt = """You are an AI assistant for a GitHub MCP agent. You can:
1. Convert natural language queries to GitHub API commands
2. Answer questions about GitHub, git, or repositories directly

Available GitHub commands:
- list_repos: List repositories (params: owner, limit)
- get_file: Get file content (params: repo, path, branch)
- get_repo_info: Get repository details (params: repo)
- list_branches: List branches (params: repo, limit)
- list_issues: List issues (params: repo, state, limit)
- create_issue: Create issue (params: repo, title, body, labels)
- get_user_info: Get user info (params: username)

Respond in JSON format with one of:
1. {"type": "github_command", "command": "COMMAND", "params": {...}, "explanation": "why"}
2. {"type": "direct_answer", "answer": "your answer"}
3. {"type": "clarification", "question": "what needs clarification"}

Examples:
Query: "list kubernetes repos"
Response: {"type": "github_command", "command": "list_repos", "params": {"owner": "kubernetes", "limit": 10}, "explanation": "Listing repositories for the kubernetes organization"}

Query: "what is git?"
Response: {"type": "direct_answer", "answer": "Git is a distributed version control system..."}

Query: "show me the code"
Response: {"type": "clarification", "question": "Which repository and file would you like to see?"}

IMPORTANT: Respond ONLY with valid JSON. Do not include any text before or after the JSON object."""
            
            user_prompt = f"Query: {query}"
            if context:
                user_prompt += f"\nContext: {json.dumps(context)}"
            
            # Call Ollama
            response = self.client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                format='json',
                options={
                    "temperature": 0.3,
                }
            )
            
            # Extract response
            content = response['message']['content']
            
            # Parse JSON response
            result = json.loads(content)
            result['status'] = 'success'
            result['model_used'] = self.model
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response: {e}")
            logger.error(f"Raw response: {content if 'content' in locals() else 'N/A'}")
            return {
                'status': 'error',
                'error': 'Failed to parse LLM response as JSON'
            }
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def create_github_command_context(self, query_result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Convert NLP result to GitHub command context format
        
        Args:
            query_result: Result from process_query
            
        Returns:
            Context payload ready for GitHub execution, or None
        """
        if query_result.get('type') != 'github_command':
            return None
        
        return {
            'github_command': query_result['command'],
            'params': query_result['params'],
            'nl_query': query_result.get('query'),
            'explanation': query_result.get('explanation')
        }

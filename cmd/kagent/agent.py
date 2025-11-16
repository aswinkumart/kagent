#!/usr/bin/env python3
"""
kagent - Kubernetes Agent that interacts with MCP server and GitHub with NLP support
"""

import os
import sys
import time
import json
import logging
import requests
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from github_mcp import GitHubMCPClient
from nlp_processor import NLPQueryProcessor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
MCP_SERVER_URL = os.getenv('MCP_SERVER_URL', 'http://localhost:8080')
AGENT_NAME = os.getenv('AGENT_NAME', 'kagent-default')
LISTEN_PORT = int(os.getenv('LISTEN_PORT', '8081'))
POLL_INTERVAL = int(os.getenv('POLL_INTERVAL', '30'))
GITHUB_TOKEN = os.getenv('GITHUB_TOKEN')
OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'mistral')

# Initialize GitHub client
github_client = GitHubMCPClient(GITHUB_TOKEN)
if GITHUB_TOKEN:
    logger.info("GitHub MCP client initialized with authentication")
else:
    logger.info("GitHub MCP client initialized (unauthenticated - limited to public repos)")

# Initialize NLP processor
nlp_processor = NLPQueryProcessor(ollama_host=OLLAMA_HOST, model=OLLAMA_MODEL)
if nlp_processor.enabled:
    logger.info(f"NLP query processor initialized with {OLLAMA_MODEL}")
else:
    logger.info("NLP query processor disabled (Ollama not available)")


class HealthHandler(BaseHTTPRequestHandler):
    """HTTP handler for health and metrics endpoints"""
    
    def log_message(self, format, *args):
        """Suppress default request logging"""
        pass
    
    def do_GET(self):
        if self.path == '/healthz':
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok')
        elif self.path == '/metrics':
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            metrics = f"""# HELP kagent_info Agent information
# TYPE kagent_info gauge
kagent_info{{agent_name="{AGENT_NAME}",mcp_server="{MCP_SERVER_URL}"}} 1
"""
            self.wfile.write(metrics.encode())
        else:
            self.send_response(404)
            self.end_headers()


def register_agent():
    """Register this agent with the MCP server"""
    try:
        payload = {
            'agent_name': AGENT_NAME,
            'registered': datetime.utcnow().isoformat() + 'Z',
            'status': 'active',
            'capabilities': {
                'github': True,
                'nlp': nlp_processor.enabled
            }
        }
        
        data = {
            'name': f'agent-{AGENT_NAME}',
            'payload': payload
        }
        
        response = requests.post(
            f'{MCP_SERVER_URL}/contexts',
            json=data,
            timeout=10
        )
        
        if response.status_code == 201:
            logger.info(f"Agent {AGENT_NAME} registered successfully")
            return True
        else:
            logger.warning(f"Failed to register agent: {response.status_code} {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error registering agent: {e}")
        return False


def poll_contexts():
    """Poll the MCP server for all contexts and process GitHub commands and NL queries"""
    try:
        response = requests.get(
            f'{MCP_SERVER_URL}/contexts',
            timeout=10
        )
        
        if response.status_code == 200:
            contexts = response.json()
            logger.info(f"Polled {len(contexts)} contexts from MCP server")
            
            # Process each context
            for name, payload in contexts.items():
                logger.info(f"  - {name}")
                
                # Skip if result already exists
                if f"{name}-result" in contexts:
                    logger.debug(f"Skipping {name} - result already exists")
                    continue
                
                # Check if this is a natural language question
                if isinstance(payload, dict) and 'question' in payload:
                    process_nl_query(name, payload)
                # Check if this is a GitHub command
                elif isinstance(payload, dict) and 'github_command' in payload:
                    process_github_command(name, payload)
            
            return contexts
        else:
            logger.warning(f"Failed to poll contexts: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"Error polling contexts: {e}")
        return None


def process_nl_query(context_name: str, payload: dict):
    """Process a natural language query from a context"""
    if not nlp_processor.enabled:
        logger.warning(f"NL query in context {context_name} but NLP processor not enabled")
        # Store error result
        create_context(f"{context_name}-result", {
            'original_context': context_name,
            'question': payload.get('question'),
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'result': {
                'status': 'error',
                'error': 'NLP processor not enabled (Ollama not available)'
            }
        })
        return
    
    question = payload.get('question')
    query_context = payload.get('context', {})
    
    logger.info(f"Processing natural language query: {question}")
    
    try:
        # Process with NLP
        nl_result = nlp_processor.process_query(question, query_context)
        
        if nl_result.get('status') != 'success':
            # Store error result
            create_context(f"{context_name}-result", {
                'original_context': context_name,
                'question': question,
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'result': nl_result
            })
            return
        
        # Check result type
        result_type = nl_result.get('type')
        
        if result_type == 'github_command':
            # Convert to GitHub command and execute
            logger.info(f"NL query mapped to GitHub command: {nl_result.get('command')}")
            
            github_payload = {
                'github_command': nl_result['command'],
                'params': nl_result['params'],
                'nl_origin': {
                    'question': question,
                    'explanation': nl_result.get('explanation')
                }
            }
            
            # Execute GitHub command
            process_github_command(context_name, github_payload)
            
        elif result_type == 'direct_answer':
            # Store direct answer
            logger.info(f"NL query answered directly")
            create_context(f"{context_name}-result", {
                'original_context': context_name,
                'question': question,
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'result': {
                    'status': 'success',
                    'type': 'direct_answer',
                    'answer': nl_result.get('answer'),
                    'model_used': nl_result.get('model_used')
                }
            })
            
        elif result_type == 'clarification':
            # Store clarification request
            logger.info(f"NL query needs clarification")
            create_context(f"{context_name}-result", {
                'original_context': context_name,
                'question': question,
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'result': {
                    'status': 'success',
                    'type': 'clarification',
                    'clarification': nl_result.get('question'),
                    'model_used': nl_result.get('model_used')
                }
            })
        else:
            logger.warning(f"Unknown NL result type: {result_type}")
            
    except Exception as e:
        logger.error(f"Error processing NL query: {e}")
        create_context(f"{context_name}-result", {
            'original_context': context_name,
            'question': question,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'result': {
                'status': 'error',
                'error': str(e)
            }
        })


def process_github_command(context_name: str, payload: dict):
    """Process a GitHub command from a context"""
    command = payload.get('github_command')
    params = payload.get('params', {})
    
    logger.info(f"Executing GitHub command: {command} with params: {params}")
    
    try:
        result = github_client.execute_command(command, params)
        
        # Store result back to MCP server
        result_context_name = f"{context_name}-result"
        result_payload = {
            'original_context': context_name,
            'command': command,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'result': result
        }
        
        # Create result context
        create_context(result_context_name, result_payload)
        
        logger.info(f"GitHub command {command} completed: {result.get('status')}")
        
    except Exception as e:
        logger.error(f"Error processing GitHub command {command}: {e}")


def create_context(name: str, payload: dict):
    """Helper to create a context in MCP server"""
    try:
        data = {
            'name': name,
            'payload': payload
        }
        
        response = requests.post(
            f'{MCP_SERVER_URL}/contexts',
            json=data,
            timeout=10
        )
        
        if response.status_code == 201:
            logger.info(f"Created context: {name}")
            return True
        else:
            logger.warning(f"Failed to create context {name}: {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"Error creating context {name}: {e}")
        return False


def start_http_server():
    """Start HTTP server in background for health/metrics"""
    import threading
    
    def run_server():
        server = HTTPServer(('0.0.0.0', LISTEN_PORT), HealthHandler)
        logger.info(f"HTTP server listening on port {LISTEN_PORT}")
        server.serve_forever()
    
    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()


def main():
    logger.info(f"kagent starting: name={AGENT_NAME}, mcp-server={MCP_SERVER_URL}")
    
    # Start HTTP server for health/metrics
    start_http_server()
    
    # Register with MCP server
    if not register_agent():
        logger.warning("Failed to register agent, continuing anyway")
    
    # Main polling loop
    logger.info(f"Starting polling loop (interval: {POLL_INTERVAL}s)")
    
    while True:
        try:
            poll_contexts()
        except Exception as e:
            logger.error(f"Error in polling loop: {e}")
        
        time.sleep(POLL_INTERVAL)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        sys.exit(0)

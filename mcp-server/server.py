#!/usr/bin/env python3
"""
MCP Server - Kubernetes-backed Model Context Protocol server
Stores model contexts as Kubernetes ConfigMaps
"""

import os
import json
import logging
from flask import Flask, request, jsonify
from kubernetes import client, config
from kubernetes.client.rest import ApiException

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configuration
NAMESPACE = os.getenv('NAMESPACE', 'mcp')
PORT = int(os.getenv('PORT', '8080'))

# Initialize Kubernetes client
try:
    config.load_incluster_config()
    logger.info("Loaded in-cluster Kubernetes config")
except:
    try:
        config.load_kube_config()
        logger.info("Loaded kubeconfig from ~/.kube/config")
    except Exception as e:
        logger.error(f"Failed to load Kubernetes config: {e}")
        raise

v1 = client.CoreV1Api()


def ensure_namespace():
    """Ensure the namespace exists, create if possible"""
    try:
        v1.read_namespace(NAMESPACE)
        logger.info(f"Namespace {NAMESPACE} exists")
    except ApiException as e:
        if e.status == 404:
            # Namespace doesn't exist, try to create it
            try:
                namespace = client.V1Namespace(
                    metadata=client.V1ObjectMeta(name=NAMESPACE)
                )
                v1.create_namespace(namespace)
                logger.info(f"Created namespace {NAMESPACE}")
            except ApiException as create_error:
                logger.warning(f"Could not create namespace: {create_error}")
        elif e.status == 403:
            logger.warning(f"Cannot check namespace existence (forbidden), assuming it exists")
        else:
            logger.error(f"Error checking namespace: {e}")


@app.route('/healthz', methods=['GET'])
def health():
    """Health check endpoint"""
    return 'ok', 200


@app.route('/contexts', methods=['GET', 'POST'])
def contexts():
    """List or create contexts"""
    if request.method == 'GET':
        return list_contexts()
    elif request.method == 'POST':
        return create_context()


@app.route('/contexts/<name>', methods=['GET', 'DELETE'])
def context_by_name(name):
    """Get or delete a specific context"""
    if request.method == 'GET':
        return get_context(name)
    elif request.method == 'DELETE':
        return delete_context(name)


def list_contexts():
    """List all contexts (ConfigMaps with label app=mcp-context)"""
    try:
        configmaps = v1.list_namespaced_config_map(
            namespace=NAMESPACE,
            label_selector='app=mcp-context'
        )
        
        result = {}
        for cm in configmaps.items:
            if 'context' in cm.data:
                try:
                    result[cm.metadata.name] = json.loads(cm.data['context'])
                except json.JSONDecodeError:
                    result[cm.metadata.name] = cm.data['context']
        
        return jsonify(result), 200
    except ApiException as e:
        logger.error(f"Error listing contexts: {e}")
        return jsonify({'error': f'Failed to list contexts: {e}'}), 500


def create_context():
    """Create a new context (ConfigMap)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Invalid JSON'}), 400
        
        name = data.get('name')
        payload = data.get('payload')
        
        if not name:
            return jsonify({'error': 'name required'}), 400
        
        # Create ConfigMap
        configmap = client.V1ConfigMap(
            metadata=client.V1ObjectMeta(
                name=name,
                labels={'app': 'mcp-context'}
            ),
            data={'context': json.dumps(payload)}
        )
        
        v1.create_namespaced_config_map(
            namespace=NAMESPACE,
            body=configmap
        )
        
        logger.info(f"Created context: {name}")
        return '', 201
    except ApiException as e:
        logger.error(f"Error creating context: {e}")
        return jsonify({'error': f'Failed to create context: {e}'}), 500
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return jsonify({'error': str(e)}), 400


def get_context(name):
    """Get a specific context"""
    try:
        configmap = v1.read_namespaced_config_map(
            name=name,
            namespace=NAMESPACE
        )
        
        if 'context' not in configmap.data:
            return jsonify({'error': 'Context data not found'}), 404
        
        try:
            payload = json.loads(configmap.data['context'])
        except json.JSONDecodeError:
            payload = configmap.data['context']
        
        return jsonify(payload), 200
    except ApiException as e:
        if e.status == 404:
            return jsonify({'error': 'Context not found'}), 404
        logger.error(f"Error getting context: {e}")
        return jsonify({'error': f'Failed to get context: {e}'}), 500


def delete_context(name):
    """Delete a context"""
    try:
        v1.delete_namespaced_config_map(
            name=name,
            namespace=NAMESPACE
        )
        logger.info(f"Deleted context: {name}")
        return '', 204
    except ApiException as e:
        if e.status == 404:
            return jsonify({'error': 'Context not found'}), 404
        logger.error(f"Error deleting context: {e}")
        return jsonify({'error': f'Failed to delete context: {e}'}), 500


if __name__ == '__main__':
    ensure_namespace()
    logger.info(f"Starting MCP server on port {PORT}, namespace {NAMESPACE}")
    app.run(host='0.0.0.0', port=PORT)

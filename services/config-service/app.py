#!/usr/bin/env python3
"""
Configuration Management Service for ANPR Production System

This service provides centralized configuration management with:
- Environment-specific configuration loading
- Configuration encryption for sensitive values
- Configuration validation and hot-reloading capabilities
- Integration with HashiCorp Vault for secure key management
"""

import os
import sys
import logging
import asyncio
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

from flask import Flask, request, jsonify
from flask_cors import CORS
import structlog

from config_manager import ConfigurationManager
from config_validator import ConfigValidator
from config_watcher import ConfigWatcher
from encryption_service import EncryptionService
from vault_client import VaultClient

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

app = Flask(__name__)
CORS(app)

# Global configuration manager instance
config_manager = None
config_watcher = None

def create_app():
    """Create and configure the Flask application."""
    global config_manager, config_watcher
    
    try:
        # Initialize configuration manager
        config_manager = ConfigurationManager()
        
        # Initialize configuration watcher for hot-reloading
        config_watcher = ConfigWatcher(config_manager)
        config_watcher.start_watching()
        
        logger.info("Configuration service initialized successfully")
        
    except Exception as e:
        logger.error("Failed to initialize configuration service", error=str(e))
        raise
    
    return app

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    try:
        # Check if configuration manager is healthy
        if config_manager and config_manager.is_healthy():
            return jsonify({
                'status': 'healthy',
                'service': 'config-service',
                'version': '1.0.0',
                'environment': config_manager.get_environment()
            }), 200
        else:
            return jsonify({
                'status': 'unhealthy',
                'service': 'config-service',
                'error': 'Configuration manager not available'
            }), 503
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        return jsonify({
            'status': 'unhealthy',
            'service': 'config-service',
            'error': str(e)
        }), 503

@app.route('/config', methods=['GET'])
def get_configuration():
    """Get configuration for a specific service or all configuration."""
    try:
        service_name = request.args.get('service')
        include_sensitive = request.args.get('include_sensitive', 'false').lower() == 'true'
        
        if service_name:
            config = config_manager.get_service_config(service_name, include_sensitive)
        else:
            config = config_manager.get_all_config(include_sensitive)
        
        return jsonify({
            'status': 'success',
            'config': config,
            'environment': config_manager.get_environment(),
            'last_updated': config_manager.get_last_updated().isoformat()
        }), 200
        
    except Exception as e:
        logger.error("Failed to get configuration", error=str(e), service=service_name)
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config', methods=['POST'])
def update_configuration():
    """Update configuration values."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                'status': 'error',
                'error': 'No configuration data provided'
            }), 400
        
        service_name = data.get('service')
        config_updates = data.get('config', {})
        
        if not service_name or not config_updates:
            return jsonify({
                'status': 'error',
                'error': 'Service name and config updates are required'
            }), 400
        
        # Update configuration
        result = config_manager.update_service_config(service_name, config_updates)
        
        return jsonify({
            'status': 'success',
            'message': f'Configuration updated for service: {service_name}',
            'updated_keys': list(config_updates.keys()),
            'validation_result': result
        }), 200
        
    except Exception as e:
        logger.error("Failed to update configuration", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/reload', methods=['POST'])
def reload_configuration():
    """Manually trigger configuration reload."""
    try:
        result = config_manager.reload_configuration()
        
        return jsonify({
            'status': 'success',
            'message': 'Configuration reloaded successfully',
            'environment': config_manager.get_environment(),
            'last_updated': config_manager.get_last_updated().isoformat(),
            'reload_result': result
        }), 200
        
    except Exception as e:
        logger.error("Failed to reload configuration", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/validate', methods=['POST'])
def validate_configuration():
    """Validate configuration against schema."""
    try:
        data = request.get_json()
        service_name = data.get('service') if data else None
        
        if service_name:
            result = config_manager.validate_service_config(service_name)
        else:
            result = config_manager.validate_all_config()
        
        return jsonify({
            'status': 'success',
            'validation_result': result,
            'is_valid': result.get('is_valid', False)
        }), 200
        
    except Exception as e:
        logger.error("Failed to validate configuration", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/encrypt', methods=['POST'])
def encrypt_configuration_value():
    """Encrypt a configuration value."""
    try:
        data = request.get_json()
        if not data or 'value' not in data:
            return jsonify({
                'status': 'error',
                'error': 'Value to encrypt is required'
            }), 400
        
        value = data['value']
        key_id = data.get('key_id', 'default')
        
        encrypted_value = config_manager.encrypt_value(value, key_id)
        
        return jsonify({
            'status': 'success',
            'encrypted_value': encrypted_value,
            'key_id': key_id
        }), 200
        
    except Exception as e:
        logger.error("Failed to encrypt configuration value", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/decrypt', methods=['POST'])
def decrypt_configuration_value():
    """Decrypt a configuration value."""
    try:
        data = request.get_json()
        if not data or 'encrypted_value' not in data:
            return jsonify({
                'status': 'error',
                'error': 'Encrypted value is required'
            }), 400
        
        encrypted_value = data['encrypted_value']
        key_id = data.get('key_id', 'default')
        
        decrypted_value = config_manager.decrypt_value(encrypted_value, key_id)
        
        return jsonify({
            'status': 'success',
            'decrypted_value': decrypted_value,
            'key_id': key_id
        }), 200
        
    except Exception as e:
        logger.error("Failed to decrypt configuration value", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/schema', methods=['GET'])
def get_configuration_schema():
    """Get configuration schema for validation."""
    try:
        service_name = request.args.get('service')
        
        if service_name:
            schema = config_manager.get_service_schema(service_name)
        else:
            schema = config_manager.get_all_schemas()
        
        return jsonify({
            'status': 'success',
            'schema': schema
        }), 200
        
    except Exception as e:
        logger.error("Failed to get configuration schema", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/version', methods=['GET'])
def get_configuration_version():
    """Get current configuration version information."""
    try:
        version_info = config_manager.get_version_info()
        
        return jsonify({
            'status': 'success',
            'version_info': version_info
        }), 200
        
    except Exception as e:
        logger.error("Failed to get configuration version", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/config/rollback', methods=['POST'])
def rollback_configuration():
    """Rollback configuration to a previous version."""
    try:
        data = request.get_json()
        version = data.get('version') if data else None
        
        if not version:
            return jsonify({
                'status': 'error',
                'error': 'Version to rollback to is required'
            }), 400
        
        result = config_manager.rollback_to_version(version)
        
        return jsonify({
            'status': 'success',
            'message': f'Configuration rolled back to version: {version}',
            'rollback_result': result
        }), 200
        
    except Exception as e:
        logger.error("Failed to rollback configuration", error=str(e))
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors."""
    return jsonify({
        'status': 'error',
        'error': 'Endpoint not found'
    }), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors."""
    logger.error("Internal server error", error=str(error))
    return jsonify({
        'status': 'error',
        'error': 'Internal server error'
    }), 500

if __name__ == '__main__':
    # Create the application
    app = create_app()
    
    # Get configuration from environment
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5005))
    debug = os.getenv('DEBUG', 'false').lower() == 'true'
    
    logger.info("Starting configuration service", host=host, port=port, debug=debug)
    
    try:
        app.run(host=host, port=port, debug=debug)
    except KeyboardInterrupt:
        logger.info("Configuration service shutting down")
        if config_watcher:
            config_watcher.stop_watching()
    except Exception as e:
        logger.error("Failed to start configuration service", error=str(e))
        sys.exit(1)
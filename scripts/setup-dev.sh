#!/bin/bash

# ANPR System Development Environment Setup Script
# This script sets up the development environment using Docker Compose

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if docker is installed
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    # Check if docker-compose is installed
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
    
    # Check if Docker daemon is running
    if ! docker info &> /dev/null; then
        log_error "Docker daemon is not running. Please start Docker first."
        exit 1
    fi
    
    log_success "Prerequisites check passed"
}

# Create necessary directories
create_directories() {
    log_info "Creating necessary directories..."
    
    directories=(
        "data/uploads"
        "data/processed"
        "data/temp"
        "models"
        "logs"
        "database/init"
        "monitoring"
    )
    
    for dir in "${directories[@]}"; do
        mkdir -p "$dir"
        log_info "Created directory: $dir"
    done
    
    log_success "Directories created successfully"
}

# Create environment files
create_env_files() {
    log_info "Creating environment files..."
    
    # Create .env file for development
    cat > .env << EOF
# ANPR System Development Environment Configuration

# Environment
NODE_ENV=development
FLASK_ENV=development
ENVIRONMENT=development

# Database
POSTGRES_DB=anpr_dev
POSTGRES_USER=anpr_user
POSTGRES_PASSWORD=anpr_dev_password
DATABASE_URL=postgresql://anpr_user:anpr_dev_password@postgres:5432/anpr_dev

# Redis
REDIS_URL=redis://redis:6379

# JWT and Security
JWT_SECRET=dev-jwt-secret-key-change-in-production
VAULT_TOKEN=dev-vault-token-change-in-production
ENCRYPTION_KEY=dev-encryption-key-256-bit-change-in-production

# Service URLs
AUTH_SERVICE_URL=http://auth-service:3001
PROCESSING_SERVICE_URL=http://processing-service:5000
DETECTION_SERVICE_URL=http://detection-service:5001
RECOGNITION_SERVICE_URL=http://recognition-service:5002
ENCRYPTION_SERVICE_URL=http://encryption-service:5003
MONITORING_SERVICE_URL=http://monitoring-service:3000
AUDIT_SERVICE_URL=http://audit-service:5004

# External Services
VAULT_URL=http://vault:8200
PROMETHEUS_URL=http://prometheus:9090
ELASTICSEARCH_URL=http://elasticsearch:9200

# Application Settings
LOG_LEVEL=DEBUG
MAX_UPLOAD_SIZE=10MB
RATE_LIMIT_PER_MINUTE=1000
SESSION_TIMEOUT_MINUTES=120
MFA_ISSUER=ANPR-Dev-System

# Performance Settings
GPU_ENABLED=false
DETECTION_CONFIDENCE_THRESHOLD=0.3
OCR_CONFIDENCE_THRESHOLD=0.5
BATCH_SIZE=3
WORKER_THREADS=1

# Security Settings
ENCRYPTION_ALGORITHM=AES-256-GCM
KEY_ROTATION_DAYS=7
AUDIT_LOG_RETENTION_YEARS=1
EOF

    log_success "Environment file created: .env"
}

# Create monitoring configuration
create_monitoring_config() {
    log_info "Creating monitoring configuration..."
    
    mkdir -p monitoring
    
    # Create Prometheus configuration
    cat > monitoring/prometheus.yml << EOF
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']
  
  - job_name: 'api-gateway'
    static_configs:
      - targets: ['api-gateway:8080']
    metrics_path: /metrics
    scrape_interval: 5s
  
  - job_name: 'auth-service'
    static_configs:
      - targets: ['auth-service:3001']
    metrics_path: /metrics
    scrape_interval: 10s
  
  - job_name: 'processing-service'
    static_configs:
      - targets: ['processing-service:5000']
    metrics_path: /metrics
    scrape_interval: 5s
  
  - job_name: 'detection-service'
    static_configs:
      - targets: ['detection-service:5001']
    metrics_path: /metrics
    scrape_interval: 10s
  
  - job_name: 'recognition-service'
    static_configs:
      - targets: ['recognition-service:5002']
    metrics_path: /metrics
    scrape_interval: 10s
EOF

    log_success "Monitoring configuration created"
}

# Create database initialization scripts
create_db_init() {
    log_info "Creating database initialization scripts..."
    
    mkdir -p database/init
    
    cat > database/init/01-create-databases.sql << EOF
-- Create databases for different services
CREATE DATABASE anpr_auth;
CREATE DATABASE anpr_monitoring;
CREATE DATABASE anpr_audit;

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE anpr_dev TO anpr_user;
GRANT ALL PRIVILEGES ON DATABASE anpr_auth TO anpr_user;
GRANT ALL PRIVILEGES ON DATABASE anpr_monitoring TO anpr_user;
GRANT ALL PRIVILEGES ON DATABASE anpr_audit TO anpr_user;
EOF

    cat > database/init/02-create-extensions.sql << EOF
-- Connect to main database and create extensions
\\c anpr_dev;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- Connect to auth database and create extensions
\\c anpr_auth;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Connect to monitoring database and create extensions
\\c anpr_monitoring;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- Connect to audit database and create extensions
\\c anpr_audit;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
EOF

    log_success "Database initialization scripts created"
}

# Download ML models (placeholder)
download_models() {
    log_info "Setting up ML models directory..."
    
    mkdir -p models
    
    # Create placeholder files for models
    cat > models/README.md << EOF
# ANPR ML Models

This directory contains the machine learning models used by the ANPR system.

## Required Models

1. **YOLO Detection Model** (detection-service)
   - File: yolo_plate_detection.pt
   - Purpose: License plate detection in images/video
   - Download from: [Your model repository]

2. **OCR Recognition Model** (recognition-service)
   - File: ocr_recognition_model.pt
   - Purpose: Text recognition from detected plates
   - Download from: [Your model repository]

## Model Setup

1. Download the required models from your model repository
2. Place them in this directory with the correct filenames
3. Ensure proper file permissions (readable by Docker containers)

## Model Versions

- Detection Model Version: v1.0.0
- Recognition Model Version: v1.0.0

## Notes

- Models should be optimized for production use
- Consider model quantization for better performance
- Regular model updates should be tested in staging first
EOF

    log_success "ML models directory setup completed"
}

# Start development environment
start_dev_environment() {
    log_info "Starting development environment..."
    
    # Pull latest images
    log_info "Pulling latest Docker images..."
    docker-compose pull
    
    # Build custom services
    log_info "Building custom services..."
    docker-compose build
    
    # Start services
    log_info "Starting services..."
    docker-compose up -d
    
    # Wait for services to be ready
    log_info "Waiting for services to be ready..."
    sleep 30
    
    # Check service health
    check_service_health
    
    log_success "Development environment started successfully!"
}

# Check service health
check_service_health() {
    log_info "Checking service health..."
    
    services=(
        "postgres:5432"
        "redis:6379"
        "prometheus:9090"
        "grafana:3000"
        "elasticsearch:9200"
    )
    
    for service in "${services[@]}"; do
        service_name=$(echo "$service" | cut -d':' -f1)
        port=$(echo "$service" | cut -d':' -f2)
        
        log_info "Checking $service_name..."
        
        # Wait for service to be ready (max 60 seconds)
        timeout=60
        while [ $timeout -gt 0 ]; do
            if docker-compose exec -T "$service_name" sh -c "exit 0" 2>/dev/null; then
                log_success "$service_name is ready"
                break
            fi
            sleep 2
            timeout=$((timeout - 2))
        done
        
        if [ $timeout -le 0 ]; then
            log_warning "$service_name may not be ready yet"
        fi
    done
}

# Show service URLs
show_service_urls() {
    log_info "Service URLs:"
    echo ""
    echo "🌐 API Gateway:      http://localhost:8080"
    echo "🔐 Auth Service:     http://localhost:3001"
    echo "⚙️  Processing:       http://localhost:5000"
    echo "🔍 Detection:        http://localhost:5001"
    echo "📝 Recognition:      http://localhost:5002"
    echo "🔒 Encryption:       http://localhost:5003"
    echo "📊 Monitoring:       http://localhost:3000"
    echo "📋 Audit:            http://localhost:5004"
    echo ""
    echo "🗄️  PostgreSQL:       localhost:5432"
    echo "🚀 Redis:            localhost:6379"
    echo "📈 Prometheus:       http://localhost:9090"
    echo "📊 Grafana:          http://localhost:3001 (admin/admin)"
    echo "🔍 Elasticsearch:    http://localhost:9200"
    echo "🔐 Vault:            http://localhost:8200"
    echo ""
    echo "📚 API Documentation: http://localhost:8080/docs"
    echo "🏥 Health Checks:     http://localhost:8080/health"
}

# Main setup function
main() {
    log_info "Setting up ANPR System development environment..."
    
    check_prerequisites
    create_directories
    create_env_files
    create_monitoring_config
    create_db_init
    download_models
    start_dev_environment
    show_service_urls
    
    log_success "Development environment setup completed!"
    log_info "Use 'docker-compose logs -f' to view logs"
    log_info "Use 'docker-compose down' to stop the environment"
}

# Handle command line arguments
case "${1:-setup}" in
    "setup")
        main
        ;;
    "start")
        start_dev_environment
        show_service_urls
        ;;
    "stop")
        log_info "Stopping development environment..."
        docker-compose down
        log_success "Development environment stopped"
        ;;
    "restart")
        log_info "Restarting development environment..."
        docker-compose down
        docker-compose up -d
        show_service_urls
        log_success "Development environment restarted"
        ;;
    "logs")
        docker-compose logs -f
        ;;
    "status")
        docker-compose ps
        ;;
    "clean")
        log_warning "This will remove all containers, volumes, and images!"
        read -p "Are you sure? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            docker-compose down -v --rmi all
            docker system prune -f
            log_success "Environment cleaned"
        else
            log_info "Clean cancelled"
        fi
        ;;
    "help")
        echo "Usage: $0 [setup|start|stop|restart|logs|status|clean|help]"
        echo ""
        echo "Commands:"
        echo "  setup    - Full setup (default)"
        echo "  start    - Start services"
        echo "  stop     - Stop services"
        echo "  restart  - Restart services"
        echo "  logs     - View logs"
        echo "  status   - Show service status"
        echo "  clean    - Clean all containers and images"
        echo "  help     - Show this help"
        ;;
    *)
        log_error "Unknown command: $1"
        echo "Use '$0 help' for usage information"
        exit 1
        ;;
esac
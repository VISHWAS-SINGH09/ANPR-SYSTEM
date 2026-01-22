#!/bin/bash

# ANPR System Deployment Script
# This script deploys the ANPR system to Kubernetes
#
# NOTE: This is a bash script for Linux/macOS.
# Windows users: Run this script using WSL (Windows Subsystem for Linux)
# or Git Bash. Alternatively, use PowerShell with equivalent commands.

set -e

# Configuration
NAMESPACE=${NAMESPACE:-anpr-system}
ENVIRONMENT=${ENVIRONMENT:-production}
REGISTRY=${REGISTRY:-your-registry.com/anpr}
TAG=${TAG:-latest}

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
    
    # Check if kubectl is installed
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl is not installed. Please install kubectl first."
        exit 1
    fi
    
    # Check if helm is installed
    if ! command -v helm &> /dev/null; then
        log_error "helm is not installed. Please install helm first."
        exit 1
    fi
    
    # Check if docker is installed
    if ! command -v docker &> /dev/null; then
        log_error "docker is not installed. Please install docker first."
        exit 1
    fi
    
    # Check kubectl connection
    if ! kubectl cluster-info &> /dev/null; then
        log_error "Cannot connect to Kubernetes cluster. Please check your kubeconfig."
        exit 1
    fi
    
    log_success "Prerequisites check passed"
}

# Build Docker images
build_images() {
    log_info "Building Docker images..."
    
    services=("api-gateway" "auth-service" "processing-service" "detection-service" "recognition-service" "encryption-service" "monitoring-service" "audit-service")
    
    for service in "${services[@]}"; do
        if [ -d "services/$service" ]; then
            log_info "Building $service..."
            docker build -t "$REGISTRY/$service:$TAG" "services/$service/"
            
            if [ $? -eq 0 ]; then
                log_success "Built $service successfully"
            else
                log_error "Failed to build $service"
                exit 1
            fi
        else
            log_warning "Service directory services/$service not found, skipping..."
        fi
    done
}

# Push Docker images
push_images() {
    log_info "Pushing Docker images to registry..."
    
    services=("api-gateway" "auth-service" "processing-service" "detection-service" "recognition-service" "encryption-service" "monitoring-service" "audit-service")
    
    for service in "${services[@]}"; do
        log_info "Pushing $service..."
        docker push "$REGISTRY/$service:$TAG"
        
        if [ $? -eq 0 ]; then
            log_success "Pushed $service successfully"
        else
            log_error "Failed to push $service"
            exit 1
        fi
    done
}

# Create namespace
create_namespace() {
    log_info "Creating namespace $NAMESPACE..."
    
    if kubectl get namespace "$NAMESPACE" &> /dev/null; then
        log_warning "Namespace $NAMESPACE already exists"
    else
        kubectl apply -f k8s/namespace.yaml
        log_success "Created namespace $NAMESPACE"
    fi
}

# Deploy infrastructure components
deploy_infrastructure() {
    log_info "Deploying infrastructure components..."
    
    # Apply RBAC
    kubectl apply -f k8s/rbac.yaml -n "$NAMESPACE"
    log_success "Applied RBAC configuration"
    
    # Apply storage
    kubectl apply -f k8s/storage.yaml -n "$NAMESPACE"
    log_success "Applied storage configuration"
    
    # Apply secrets and configmaps
    kubectl apply -f k8s/secrets.yaml -n "$NAMESPACE"
    kubectl apply -f k8s/configmap.yaml -n "$NAMESPACE"
    log_success "Applied secrets and configmaps"
    
    # Deploy PostgreSQL
    kubectl apply -f k8s/postgres.yaml -n "$NAMESPACE"
    log_info "Waiting for PostgreSQL to be ready..."
    kubectl wait --for=condition=ready pod -l app=postgres -n "$NAMESPACE" --timeout=300s
    log_success "PostgreSQL is ready"
    
    # Deploy Redis
    kubectl apply -f k8s/redis.yaml -n "$NAMESPACE"
    log_info "Waiting for Redis to be ready..."
    kubectl wait --for=condition=ready pod -l app=redis -n "$NAMESPACE" --timeout=300s
    log_success "Redis is ready"
    
    # Deploy monitoring
    kubectl apply -f k8s/monitoring.yaml -n "$NAMESPACE"
    log_success "Applied monitoring configuration"
}

# Deploy application services
deploy_services() {
    log_info "Deploying application services..."
    
    # Update image tags in deployment files
    update_image_tags
    
    # Deploy services in order
    services=("auth-service" "encryption-service" "detection-service" "recognition-service" "processing-service" "audit-service" "api-gateway")
    
    for service in "${services[@]}"; do
        if [ -f "k8s/$service.yaml" ]; then
            log_info "Deploying $service..."
            kubectl apply -f "k8s/$service.yaml" -n "$NAMESPACE"
            
            # Wait for deployment to be ready
            kubectl wait --for=condition=available deployment/"$service" -n "$NAMESPACE" --timeout=300s
            log_success "Deployed $service successfully"
        else
            log_warning "Deployment file k8s/$service.yaml not found, skipping..."
        fi
    done
}

# Update image tags in deployment files
update_image_tags() {
    log_info "Updating image tags to $TAG..."
    
    # Create temporary directory for modified files
    mkdir -p tmp/k8s
    
    # Update image tags in deployment files
    for file in k8s/*.yaml; do
        if [[ "$file" == *"service"* ]] && [[ "$file" != *"postgres"* ]] && [[ "$file" != *"redis"* ]]; then
            sed "s|image: anpr/|image: $REGISTRY/|g; s|:latest|:$TAG|g" "$file" > "tmp/$file"
        else
            cp "$file" "tmp/$file"
        fi
    done
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    # Check all pods are running
    log_info "Checking pod status..."
    kubectl get pods -n "$NAMESPACE"
    
    # Check services
    log_info "Checking services..."
    kubectl get services -n "$NAMESPACE"
    
    # Check ingress
    log_info "Checking ingress..."
    kubectl get ingress -n "$NAMESPACE"
    
    # Run health checks
    log_info "Running health checks..."
    
    # Wait for all deployments to be ready
    kubectl wait --for=condition=available deployment --all -n "$NAMESPACE" --timeout=600s
    
    if [ $? -eq 0 ]; then
        log_success "All deployments are ready"
    else
        log_error "Some deployments are not ready"
        kubectl get pods -n "$NAMESPACE" | grep -v Running
        exit 1
    fi
    
    log_success "Deployment verification completed"
}

# Cleanup function
cleanup() {
    log_info "Cleaning up temporary files..."
    rm -rf tmp/
}

# Main deployment function
main() {
    log_info "Starting ANPR System deployment to $ENVIRONMENT environment..."
    log_info "Namespace: $NAMESPACE"
    log_info "Registry: $REGISTRY"
    log_info "Tag: $TAG"
    
    # Set trap for cleanup
    trap cleanup EXIT
    
    # Run deployment steps
    check_prerequisites
    
    if [ "$SKIP_BUILD" != "true" ]; then
        build_images
        push_images
    else
        log_warning "Skipping image build and push (SKIP_BUILD=true)"
    fi
    
    create_namespace
    deploy_infrastructure
    deploy_services
    verify_deployment
    
    log_success "ANPR System deployment completed successfully!"
    log_info "Access the system at: https://anpr.yourdomain.com"
    log_info "Grafana dashboard: https://anpr.yourdomain.com/grafana"
    log_info "Prometheus metrics: https://anpr.yourdomain.com/prometheus"
}

# Handle command line arguments
case "${1:-deploy}" in
    "deploy")
        main
        ;;
    "build")
        check_prerequisites
        build_images
        ;;
    "push")
        check_prerequisites
        push_images
        ;;
    "infrastructure")
        check_prerequisites
        create_namespace
        deploy_infrastructure
        ;;
    "services")
        check_prerequisites
        deploy_services
        ;;
    "verify")
        verify_deployment
        ;;
    "help")
        echo "Usage: $0 [deploy|build|push|infrastructure|services|verify|help]"
        echo ""
        echo "Commands:"
        echo "  deploy         - Full deployment (default)"
        echo "  build          - Build Docker images only"
        echo "  push           - Push Docker images only"
        echo "  infrastructure - Deploy infrastructure only"
        echo "  services       - Deploy services only"
        echo "  verify         - Verify deployment"
        echo "  help           - Show this help"
        echo ""
        echo "Environment variables:"
        echo "  NAMESPACE      - Kubernetes namespace (default: anpr-system)"
        echo "  ENVIRONMENT    - Environment name (default: production)"
        echo "  REGISTRY       - Docker registry (default: your-registry.com/anpr)"
        echo "  TAG            - Docker image tag (default: latest)"
        echo "  SKIP_BUILD     - Skip build and push (default: false)"
        ;;
    *)
        log_error "Unknown command: $1"
        echo "Use '$0 help' for usage information"
        exit 1
        ;;
esac
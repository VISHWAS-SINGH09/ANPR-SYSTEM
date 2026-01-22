# ANPR Production System - Containerization Setup

This document provides comprehensive instructions for setting up the containerized ANPR Production System with Docker and Kubernetes.

## 🏗️ Architecture Overview

The ANPR system is built using a microservices architecture with the following components:

### Core Services
- **API Gateway** (Node.js) - Request routing, rate limiting, authentication
- **Auth Service** (Node.js) - Multi-factor authentication, JWT tokens, RBAC
- **Processing Service** (Python/Flask) - Main processing pipeline orchestration
- **Detection Service** (Python/Flask) - License plate detection using YOLO
- **Recognition Service** (Python/Flask) - OCR text recognition
- **Encryption Service** (Python/Flask) - Data encryption/decryption, key management
- **Monitoring Service** (Node.js) - System health monitoring and alerting
- **Audit Service** (Python/Flask) - Security audit logging

### Infrastructure Services
- **PostgreSQL** - Primary database with master-slave replication
- **Redis** - Caching and session storage
- **HashiCorp Vault** - Secrets and key management
- **Prometheus** - Metrics collection
- **Grafana** - Monitoring dashboards
- **Elasticsearch** - Log search and analysis

## 🚀 Quick Start

### Development Environment

1. **Prerequisites**
   ```bash
   # Install Docker and Docker Compose
   # Windows: Download Docker Desktop
   # Linux: Install docker and docker-compose packages
   # macOS: Download Docker Desktop
   ```

2. **Setup Development Environment**
   ```bash
   # Make scripts executable (Linux/macOS)
   chmod +x scripts/setup-dev.sh scripts/deploy.sh
   
   # Run setup script
   ./scripts/setup-dev.sh setup
   ```

3. **Access Services**
   - API Gateway: http://localhost:8080
   - Grafana Dashboard: http://localhost:3001 (admin/admin)
   - Prometheus: http://localhost:9090
   - API Documentation: http://localhost:8080/docs

### Production Deployment

1. **Prerequisites**
   ```bash
   # Install kubectl, helm, and docker
   # Configure kubectl to connect to your Kubernetes cluster
   kubectl cluster-info
   ```

2. **Configure Registry**
   ```bash
   export REGISTRY=your-registry.com/anpr
   export TAG=v1.0.0
   export NAMESPACE=anpr-system
   ```

3. **Deploy to Kubernetes**
   ```bash
   ./scripts/deploy.sh deploy
   ```

## 📁 Project Structure

```
ANPR-System/
├── docker-compose.yml          # Development environment
├── k8s/                        # Kubernetes manifests
│   ├── namespace.yaml          # Namespace definitions
│   ├── configmap.yaml          # Configuration management
│   ├── secrets.yaml            # Secrets management
│   ├── rbac.yaml              # Security policies
│   ├── storage.yaml           # Persistent volumes
│   ├── postgres.yaml          # Database deployment
│   ├── redis.yaml             # Cache deployment
│   ├── api-gateway.yaml       # API Gateway service
│   ├── auth-service.yaml      # Authentication service
│   ├── processing-service.yaml # Processing pipeline
│   ├── detection-service.yaml  # Detection engine
│   ├── recognition-service.yaml # Recognition engine
│   └── monitoring.yaml        # Monitoring stack
├── services/                  # Microservice implementations
│   ├── api-gateway/           # API Gateway service
│   ├── auth-service/          # Authentication service
│   ├── processing-service/    # Processing pipeline
│   ├── detection-service/     # Detection engine
│   ├── recognition-service/   # Recognition engine
│   ├── encryption-service/    # Encryption service
│   ├── monitoring-service/    # Monitoring service
│   └── audit-service/         # Audit logging
├── scripts/                   # Deployment scripts
│   ├── deploy.sh             # Production deployment
│   └── setup-dev.sh          # Development setup
└── README-CONTAINERIZATION.md # This file
```

## 🔧 Configuration Management

### Environment Separation

The system supports three environments with different configurations:

1. **Development** (`anpr-system-dev`)
   - Debug logging enabled
   - Relaxed security settings
   - Higher rate limits for testing
   - Shorter key rotation periods

2. **Staging** (`anpr-system-staging`)
   - Production-like configuration
   - Moderate security settings
   - Testing-friendly timeouts
   - Intermediate retention periods

3. **Production** (`anpr-system`)
   - Maximum security settings
   - Strict rate limiting
   - Long retention periods
   - Comprehensive audit logging

### Configuration Files

- **ConfigMaps**: Non-sensitive configuration (URLs, timeouts, thresholds)
- **Secrets**: Sensitive data (passwords, tokens, encryption keys)
- **Environment Variables**: Runtime configuration

### Security Configuration

```yaml
# Example security settings
ENCRYPTION_ALGORITHM: "AES-256-GCM"
KEY_ROTATION_DAYS: "90"
SESSION_TIMEOUT_MINUTES: "30"
RATE_LIMIT_PER_MINUTE: "100"
AUDIT_LOG_RETENTION_YEARS: "7"
```

## 🐳 Docker Configuration

### Health Checks

All services include comprehensive health checks:

```dockerfile
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1
```

### Resource Limits

Production deployments include resource limits:

```yaml
resources:
  requests:
    memory: "256Mi"
    cpu: "250m"
  limits:
    memory: "512Mi"
    cpu: "500m"
```

### Security Context

All containers run with security hardening:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
    - ALL
```

## ☸️ Kubernetes Configuration

### Auto-scaling

Horizontal Pod Autoscaler (HPA) configuration:

```yaml
spec:
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### Service Discovery

Services communicate using Kubernetes DNS:
- `auth-service:3001`
- `processing-service:5000`
- `detection-service:5001`

### Persistent Storage

- **Database**: 50Gi SSD storage with replication
- **File Uploads**: 100Gi shared storage
- **Processed Data**: 200Gi shared storage
- **ML Models**: 20Gi read-only storage
- **Logs**: 50Gi shared storage
- **Backups**: 500Gi standard storage

### Network Policies

Micro-segmentation with network policies:
- Ingress only from API Gateway
- Egress to required services only
- DNS resolution allowed
- External HTTPS for webhooks

## 📊 Monitoring and Observability

### Metrics Collection

Prometheus scrapes metrics from all services:
- HTTP request rates and latencies
- Database connection pools
- Memory and CPU usage
- Custom business metrics

### Alerting Rules

Pre-configured alerts for:
- High error rates (>10%)
- High latency (>2 seconds)
- Service downtime
- Resource exhaustion
- Security events

### Dashboards

Grafana dashboards for:
- System overview
- Service-specific metrics
- Database performance
- Security monitoring
- Business metrics

## 🔒 Security Features

### Network Security

- TLS 1.3 for all communications
- Mutual TLS between services
- Network policies for micro-segmentation
- Ingress controller with SSL termination

### Authentication & Authorization

- Multi-factor authentication (TOTP, SMS, email)
- JWT tokens with refresh mechanism
- Role-based access control (RBAC)
- Session management with timeouts

### Data Protection

- AES-256-GCM encryption at rest
- Encrypted database backups
- Secure key management with Vault
- Automatic key rotation (90 days)

### Audit & Compliance

- Comprehensive audit logging
- Tamper-evident log storage
- 7-year retention for compliance
- Digital signatures for log integrity

## 🚀 Deployment Commands

### Development Environment

```bash
# Setup development environment
./scripts/setup-dev.sh setup

# Start services
./scripts/setup-dev.sh start

# View logs
./scripts/setup-dev.sh logs

# Stop services
./scripts/setup-dev.sh stop

# Clean environment
./scripts/setup-dev.sh clean
```

### Production Deployment

```bash
# Full deployment
./scripts/deploy.sh deploy

# Build images only
./scripts/deploy.sh build

# Deploy infrastructure only
./scripts/deploy.sh infrastructure

# Deploy services only
./scripts/deploy.sh services

# Verify deployment
./scripts/deploy.sh verify
```

### Environment Variables

```bash
# Registry configuration
export REGISTRY=your-registry.com/anpr
export TAG=v1.0.0

# Deployment configuration
export NAMESPACE=anpr-system
export ENVIRONMENT=production

# Skip build for faster deployment
export SKIP_BUILD=true
```

## 🔧 Troubleshooting

### Common Issues

1. **Pod Startup Failures**
   ```bash
   kubectl describe pod <pod-name> -n anpr-system
   kubectl logs <pod-name> -n anpr-system
   ```

2. **Service Communication Issues**
   ```bash
   kubectl get services -n anpr-system
   kubectl get endpoints -n anpr-system
   ```

3. **Storage Issues**
   ```bash
   kubectl get pvc -n anpr-system
   kubectl describe pvc <pvc-name> -n anpr-system
   ```

4. **Network Connectivity**
   ```bash
   kubectl get networkpolicies -n anpr-system
   kubectl describe networkpolicy <policy-name> -n anpr-system
   ```

### Health Checks

```bash
# Check all pod health
kubectl get pods -n anpr-system

# Check service endpoints
kubectl get endpoints -n anpr-system

# Check ingress status
kubectl get ingress -n anpr-system

# Test service connectivity
kubectl exec -it <pod-name> -n anpr-system -- curl http://service-name:port/health
```

### Log Analysis

```bash
# View service logs
kubectl logs -f deployment/api-gateway -n anpr-system

# View all logs with labels
kubectl logs -l app=processing-service -n anpr-system

# View previous container logs
kubectl logs <pod-name> -n anpr-system --previous
```

## 📈 Performance Optimization

### Resource Tuning

1. **CPU Optimization**
   - Detection service: 2 CPU cores for ML inference
   - Processing service: 1 CPU core for orchestration
   - API Gateway: 0.5 CPU cores for routing

2. **Memory Optimization**
   - Detection service: 2Gi for model loading
   - Recognition service: 1Gi for OCR processing
   - Database: 1Gi for connection pooling

3. **Storage Optimization**
   - Use SSD storage for databases
   - Separate storage classes for different workloads
   - Regular cleanup of temporary files

### Scaling Configuration

```yaml
# Auto-scaling based on load
behavior:
  scaleUp:
    stabilizationWindowSeconds: 60
    policies:
    - type: Percent
      value: 100
      periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
    - type: Percent
      value: 10
      periodSeconds: 60
```

## 🔄 CI/CD Integration

### GitLab CI Example

```yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - docker build -t $REGISTRY/api-gateway:$CI_COMMIT_SHA services/api-gateway/
    - docker push $REGISTRY/api-gateway:$CI_COMMIT_SHA

deploy:
  stage: deploy
  script:
    - export TAG=$CI_COMMIT_SHA
    - ./scripts/deploy.sh deploy
  only:
    - main
```

### GitHub Actions Example

```yaml
name: Deploy ANPR System

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v2
    - name: Deploy to Kubernetes
      env:
        REGISTRY: ${{ secrets.REGISTRY }}
        TAG: ${{ github.sha }}
      run: ./scripts/deploy.sh deploy
```

## 📚 Additional Resources

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)
- [Prometheus Monitoring](https://prometheus.io/docs/)
- [Grafana Dashboards](https://grafana.com/docs/)
- [HashiCorp Vault](https://www.vaultproject.io/docs/)

## 🆘 Support

For issues and questions:
1. Check the troubleshooting section above
2. Review service logs using kubectl
3. Check Grafana dashboards for system health
4. Consult the monitoring alerts in Prometheus

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.
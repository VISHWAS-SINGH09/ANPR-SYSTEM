# ANPR Production System Makefile
# Provides convenient commands for development and deployment

# Configuration
REGISTRY ?= your-registry.com/anpr
TAG ?= latest
NAMESPACE ?= anpr-system
ENVIRONMENT ?= production

# Colors for output
RED := \033[0;31m
GREEN := \033[0;32m
YELLOW := \033[1;33m
BLUE := \033[0;34m
NC := \033[0m # No Color

# Default target
.DEFAULT_GOAL := help

# Help target
.PHONY: help
help: ## Show this help message
	@echo "$(BLUE)ANPR Production System - Available Commands$(NC)"
	@echo ""
	@awk 'BEGIN {FS = ":.*##"} /^[a-zA-Z_-]+:.*?##/ { printf "  $(GREEN)%-20s$(NC) %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
	@echo ""
	@echo "$(YELLOW)Environment Variables:$(NC)"
	@echo "  REGISTRY    Docker registry (default: $(REGISTRY))"
	@echo "  TAG         Docker image tag (default: $(TAG))"
	@echo "  NAMESPACE   Kubernetes namespace (default: $(NAMESPACE))"
	@echo "  ENVIRONMENT Environment name (default: $(ENVIRONMENT))"

# Development Environment
.PHONY: dev-setup
dev-setup: ## Setup development environment
	@echo "$(BLUE)Setting up development environment...$(NC)"
	@chmod +x scripts/setup-dev.sh scripts/deploy.sh
	@./scripts/setup-dev.sh setup

.PHONY: dev-start
dev-start: ## Start development services
	@echo "$(BLUE)Starting development services...$(NC)"
	@./scripts/setup-dev.sh start

.PHONY: dev-stop
dev-stop: ## Stop development services
	@echo "$(BLUE)Stopping development services...$(NC)"
	@./scripts/setup-dev.sh stop

.PHONY: dev-restart
dev-restart: ## Restart development services
	@echo "$(BLUE)Restarting development services...$(NC)"
	@./scripts/setup-dev.sh restart

.PHONY: dev-logs
dev-logs: ## View development logs
	@./scripts/setup-dev.sh logs

.PHONY: dev-status
dev-status: ## Show development service status
	@./scripts/setup-dev.sh status

.PHONY: dev-clean
dev-clean: ## Clean development environment
	@echo "$(YELLOW)Warning: This will remove all containers and data!$(NC)"
	@read -p "Are you sure? (y/N): " confirm && [ "$$confirm" = "y" ] || exit 1
	@./scripts/setup-dev.sh clean

# Docker Operations
.PHONY: build
build: ## Build all Docker images
	@echo "$(BLUE)Building Docker images...$(NC)"
	@REGISTRY=$(REGISTRY) TAG=$(TAG) ./scripts/deploy.sh build

.PHONY: push
push: ## Push Docker images to registry
	@echo "$(BLUE)Pushing Docker images...$(NC)"
	@REGISTRY=$(REGISTRY) TAG=$(TAG) ./scripts/deploy.sh push

.PHONY: build-push
build-push: build push ## Build and push Docker images

# Individual service builds
.PHONY: build-api-gateway
build-api-gateway: ## Build API Gateway image
	@echo "$(BLUE)Building API Gateway...$(NC)"
	@docker build -t $(REGISTRY)/api-gateway:$(TAG) services/api-gateway/

.PHONY: build-auth-service
build-auth-service: ## Build Auth Service image
	@echo "$(BLUE)Building Auth Service...$(NC)"
	@docker build -t $(REGISTRY)/auth-service:$(TAG) services/auth-service/

.PHONY: build-processing-service
build-processing-service: ## Build Processing Service image
	@echo "$(BLUE)Building Processing Service...$(NC)"
	@docker build -t $(REGISTRY)/processing-service:$(TAG) services/processing-service/

.PHONY: build-detection-service
build-detection-service: ## Build Detection Service image
	@echo "$(BLUE)Building Detection Service...$(NC)"
	@docker build -t $(REGISTRY)/detection-service:$(TAG) services/detection-service/

.PHONY: build-recognition-service
build-recognition-service: ## Build Recognition Service image
	@echo "$(BLUE)Building Recognition Service...$(NC)"
	@docker build -t $(REGISTRY)/recognition-service:$(TAG) services/recognition-service/

# Kubernetes Operations
.PHONY: k8s-deploy
k8s-deploy: ## Deploy to Kubernetes
	@echo "$(BLUE)Deploying to Kubernetes...$(NC)"
	@REGISTRY=$(REGISTRY) TAG=$(TAG) NAMESPACE=$(NAMESPACE) ./scripts/deploy.sh deploy

.PHONY: k8s-infrastructure
k8s-infrastructure: ## Deploy infrastructure only
	@echo "$(BLUE)Deploying infrastructure...$(NC)"
	@NAMESPACE=$(NAMESPACE) ./scripts/deploy.sh infrastructure

.PHONY: k8s-services
k8s-services: ## Deploy services only
	@echo "$(BLUE)Deploying services...$(NC)"
	@REGISTRY=$(REGISTRY) TAG=$(TAG) NAMESPACE=$(NAMESPACE) ./scripts/deploy.sh services

.PHONY: k8s-verify
k8s-verify: ## Verify Kubernetes deployment
	@echo "$(BLUE)Verifying deployment...$(NC)"
	@NAMESPACE=$(NAMESPACE) ./scripts/deploy.sh verify

.PHONY: k8s-status
k8s-status: ## Show Kubernetes status
	@echo "$(BLUE)Kubernetes Status:$(NC)"
	@kubectl get pods -n $(NAMESPACE)
	@echo ""
	@kubectl get services -n $(NAMESPACE)
	@echo ""
	@kubectl get ingress -n $(NAMESPACE)

.PHONY: k8s-logs
k8s-logs: ## View Kubernetes logs
	@echo "$(BLUE)Recent logs from all services:$(NC)"
	@kubectl logs -l component=gateway -n $(NAMESPACE) --tail=50
	@kubectl logs -l component=authentication -n $(NAMESPACE) --tail=50
	@kubectl logs -l component=processing -n $(NAMESPACE) --tail=50

.PHONY: k8s-delete
k8s-delete: ## Delete Kubernetes deployment
	@echo "$(YELLOW)Warning: This will delete the entire deployment!$(NC)"
	@read -p "Are you sure? (y/N): " confirm && [ "$$confirm" = "y" ] || exit 1
	@kubectl delete namespace $(NAMESPACE)

# Monitoring and Debugging
.PHONY: logs-api-gateway
logs-api-gateway: ## View API Gateway logs
	@kubectl logs -f deployment/api-gateway -n $(NAMESPACE)

.PHONY: logs-auth-service
logs-auth-service: ## View Auth Service logs
	@kubectl logs -f deployment/auth-service -n $(NAMESPACE)

.PHONY: logs-processing-service
logs-processing-service: ## View Processing Service logs
	@kubectl logs -f deployment/processing-service -n $(NAMESPACE)

.PHONY: logs-detection-service
logs-detection-service: ## View Detection Service logs
	@kubectl logs -f deployment/detection-service -n $(NAMESPACE)

.PHONY: logs-recognition-service
logs-recognition-service: ## View Recognition Service logs
	@kubectl logs -f deployment/recognition-service -n $(NAMESPACE)

.PHONY: shell-api-gateway
shell-api-gateway: ## Shell into API Gateway pod
	@kubectl exec -it deployment/api-gateway -n $(NAMESPACE) -- /bin/sh

.PHONY: shell-processing-service
shell-processing-service: ## Shell into Processing Service pod
	@kubectl exec -it deployment/processing-service -n $(NAMESPACE) -- /bin/bash

# Database Operations
.PHONY: db-connect
db-connect: ## Connect to PostgreSQL database
	@kubectl exec -it statefulset/postgres -n $(NAMESPACE) -- psql -U anpr_user -d anpr_main

.PHONY: db-backup
db-backup: ## Create database backup
	@echo "$(BLUE)Creating database backup...$(NC)"
	@kubectl exec statefulset/postgres -n $(NAMESPACE) -- pg_dump -U anpr_user anpr_main > backup-$(shell date +%Y%m%d-%H%M%S).sql
	@echo "$(GREEN)Backup created: backup-$(shell date +%Y%m%d-%H%M%S).sql$(NC)"

.PHONY: redis-cli
redis-cli: ## Connect to Redis CLI
	@kubectl exec -it statefulset/redis -n $(NAMESPACE) -- redis-cli

# Security Operations
.PHONY: vault-status
vault-status: ## Check Vault status
	@kubectl exec -it statefulset/vault -n $(NAMESPACE) -- vault status

.PHONY: vault-unseal
vault-unseal: ## Unseal Vault (interactive)
	@echo "$(YELLOW)Enter unseal keys when prompted$(NC)"
	@kubectl exec -it statefulset/vault -n $(NAMESPACE) -- vault operator unseal

.PHONY: secrets-update
secrets-update: ## Update Kubernetes secrets
	@echo "$(BLUE)Updating secrets...$(NC)"
	@kubectl apply -f k8s/secrets.yaml -n $(NAMESPACE)

# Testing and Validation
.PHONY: test-health
test-health: ## Test service health endpoints
	@echo "$(BLUE)Testing health endpoints...$(NC)"
	@kubectl get pods -n $(NAMESPACE) -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' | while read pod; do \
		echo "Testing $$pod..."; \
		kubectl exec $$pod -n $(NAMESPACE) -- curl -f http://localhost:8080/health 2>/dev/null || echo "Health check failed for $$pod"; \
	done

.PHONY: test-connectivity
test-connectivity: ## Test inter-service connectivity
	@echo "$(BLUE)Testing service connectivity...$(NC)"
	@kubectl run test-pod --image=curlimages/curl --rm -it --restart=Never -n $(NAMESPACE) -- /bin/sh

.PHONY: load-test
load-test: ## Run basic load test
	@echo "$(BLUE)Running load test...$(NC)"
	@kubectl run load-test --image=williamyeh/wrk --rm -it --restart=Never -n $(NAMESPACE) -- wrk -t4 -c100 -d30s http://api-gateway-service:8080/health

# Maintenance Operations
.PHONY: scale-up
scale-up: ## Scale up all services
	@echo "$(BLUE)Scaling up services...$(NC)"
	@kubectl scale deployment api-gateway --replicas=5 -n $(NAMESPACE)
	@kubectl scale deployment auth-service --replicas=3 -n $(NAMESPACE)
	@kubectl scale deployment processing-service --replicas=4 -n $(NAMESPACE)

.PHONY: scale-down
scale-down: ## Scale down all services
	@echo "$(BLUE)Scaling down services...$(NC)"
	@kubectl scale deployment api-gateway --replicas=2 -n $(NAMESPACE)
	@kubectl scale deployment auth-service --replicas=1 -n $(NAMESPACE)
	@kubectl scale deployment processing-service --replicas=1 -n $(NAMESPACE)

.PHONY: restart-all
restart-all: ## Restart all deployments
	@echo "$(BLUE)Restarting all deployments...$(NC)"
	@kubectl rollout restart deployment -n $(NAMESPACE)

.PHONY: update-config
update-config: ## Update configuration
	@echo "$(BLUE)Updating configuration...$(NC)"
	@kubectl apply -f k8s/configmap.yaml -n $(NAMESPACE)
	@kubectl rollout restart deployment -n $(NAMESPACE)

# Cleanup Operations
.PHONY: clean-images
clean-images: ## Clean unused Docker images
	@echo "$(BLUE)Cleaning unused Docker images...$(NC)"
	@docker image prune -f
	@docker system prune -f

.PHONY: clean-volumes
clean-volumes: ## Clean unused Docker volumes
	@echo "$(YELLOW)Warning: This will remove unused volumes!$(NC)"
	@read -p "Are you sure? (y/N): " confirm && [ "$$confirm" = "y" ] || exit 1
	@docker volume prune -f

# Environment-specific targets
.PHONY: deploy-dev
deploy-dev: ## Deploy to development environment
	@$(MAKE) k8s-deploy NAMESPACE=anpr-system-dev ENVIRONMENT=development

.PHONY: deploy-staging
deploy-staging: ## Deploy to staging environment
	@$(MAKE) k8s-deploy NAMESPACE=anpr-system-staging ENVIRONMENT=staging

.PHONY: deploy-prod
deploy-prod: ## Deploy to production environment
	@$(MAKE) k8s-deploy NAMESPACE=anpr-system ENVIRONMENT=production

# Quick commands
.PHONY: quick-dev
quick-dev: dev-setup dev-start ## Quick development setup and start

.PHONY: quick-deploy
quick-deploy: build-push k8s-deploy ## Quick build, push, and deploy

.PHONY: quick-restart
quick-restart: build-push k8s-services ## Quick rebuild and redeploy services

# Validation targets
.PHONY: validate-k8s
validate-k8s: ## Validate Kubernetes manifests
	@echo "$(BLUE)Validating Kubernetes manifests...$(NC)"
	@for file in k8s/*.yaml; do \
		echo "Validating $$file..."; \
		kubectl apply --dry-run=client -f $$file || exit 1; \
	done
	@echo "$(GREEN)All manifests are valid$(NC)"

.PHONY: validate-docker
validate-docker: ## Validate Dockerfiles
	@echo "$(BLUE)Validating Dockerfiles...$(NC)"
	@for dockerfile in services/*/Dockerfile; do \
		echo "Validating $$dockerfile..."; \
		docker build --no-cache -f $$dockerfile $$(dirname $$dockerfile) > /dev/null || exit 1; \
	done
	@echo "$(GREEN)All Dockerfiles are valid$(NC)"

# Documentation
.PHONY: docs
docs: ## Generate documentation
	@echo "$(BLUE)Documentation available:$(NC)"
	@echo "  - README-CONTAINERIZATION.md - Containerization setup guide"
	@echo "  - k8s/ - Kubernetes manifests"
	@echo "  - scripts/ - Deployment scripts"
	@echo "  - services/ - Service implementations"

# Version information
.PHONY: version
version: ## Show version information
	@echo "$(BLUE)ANPR Production System$(NC)"
	@echo "Registry: $(REGISTRY)"
	@echo "Tag: $(TAG)"
	@echo "Namespace: $(NAMESPACE)"
	@echo "Environment: $(ENVIRONMENT)"
	@echo ""
	@echo "$(BLUE)Tool Versions:$(NC)"
	@docker --version 2>/dev/null || echo "Docker: Not installed"
	@kubectl version --client --short 2>/dev/null || echo "kubectl: Not installed"
	@helm version --short 2>/dev/null || echo "Helm: Not installed"
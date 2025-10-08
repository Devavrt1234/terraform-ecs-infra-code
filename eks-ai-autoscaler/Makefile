# gRPC Event-Driven Autoscaler Makefile

# Image URL to use all building/pushing image targets
IMG_REGISTRY ?= ghcr.io
IMG_REPOSITORY ?= grpc-autoscaler/operator
IMG_TAG ?= latest
IMG ?= $(IMG_REGISTRY)/$(IMG_REPOSITORY):$(IMG_TAG)

# Kubernetes cluster context
KUBECONFIG ?= ~/.kube/config
NAMESPACE ?= grpc-autoscaler-system

# Go parameters
GOCMD = go
GOBUILD = $(GOCMD) build
GOCLEAN = $(GOCMD) clean
GOTEST = $(GOCMD) test
GOGET = $(GOCMD) get
GOMOD = $(GOCMD) mod

# Binary names
OPERATOR_BINARY = grpc-autoscaler-operator
METRICS_BINARY = grpc-metrics-collector

# Build directories
BUILD_DIR = build
DIST_DIR = dist

# Test parameters  
COVERAGE_FILE = coverage.out
TEST_TIMEOUT = 300s

.PHONY: all build clean test coverage deps docker-build docker-push deploy undeploy install uninstall help

## Build

all: build ## Build all binaries

build: deps ## Build the operator binary
	mkdir -p $(BUILD_DIR)
	cd operator && CGO_ENABLED=0 GOOS=linux GOARCH=amd64 $(GOBUILD) -a -installsuffix cgo -o ../$(BUILD_DIR)/$(OPERATOR_BINARY) ./cmd/main.go

build-local: deps ## Build binary for local OS
	mkdir -p $(BUILD_DIR)
	cd operator && $(GOBUILD) -o ../$(BUILD_DIR)/$(OPERATOR_BINARY) ./cmd/main.go

deps: ## Download dependencies
	cd operator && $(GOMOD) download
	cd operator && $(GOMOD) tidy

## Testing

test: ## Run tests
	cd operator && $(GOTEST) -timeout $(TEST_TIMEOUT) -v ./...

test-unit: ## Run unit tests only
	cd operator && $(GOTEST) -short -timeout $(TEST_TIMEOUT) -v ./pkg/...

test-integration: ## Run integration tests
	cd operator && $(GOTEST) -timeout $(TEST_TIMEOUT) -v ./tests/integration/...

coverage: ## Run tests with coverage
	cd operator && $(GOTEST) -timeout $(TEST_TIMEOUT) -coverprofile=../$(COVERAGE_FILE) -covermode=atomic ./...
	go tool cover -html=$(COVERAGE_FILE) -o coverage.html
	@echo "Coverage report generated: coverage.html"

benchmark: ## Run benchmarks
	cd operator && $(GOTEST) -bench=. -benchmem ./...

## Docker

docker-build: ## Build docker image
	docker build -t $(IMG) -f operator/Dockerfile .

docker-push: ## Push docker image
	docker push $(IMG)

docker-run: docker-build ## Run operator locally in docker
	docker run --rm -v $(KUBECONFIG):/root/.kube/config:ro $(IMG)

## Kubernetes Deployment

install-crds: ## Install CRDs
	kubectl apply -f manifests/crds/

uninstall-crds: ## Uninstall CRDs
	kubectl delete -f manifests/crds/ --ignore-not-found=true

install-rbac: ## Install RBAC
	kubectl apply -f manifests/rbac/

deploy: docker-build docker-push install-crds install-rbac ## Deploy operator to cluster
	@echo "Deploying gRPC Autoscaler operator..."
	kubectl create namespace $(NAMESPACE) --dry-run=client -o yaml | kubectl apply -f -
	envsubst < manifests/deployments/operator.yaml | kubectl apply -n $(NAMESPACE) -f -
	kubectl wait --for=condition=available --timeout=300s deployment/grpc-autoscaler-operator -n $(NAMESPACE)
	@echo "✅ gRPC Autoscaler deployed successfully!"

undeploy: ## Remove operator from cluster
	kubectl delete namespace $(NAMESPACE) --ignore-not-found=true
	$(MAKE) uninstall-crds

install: install-crds install-rbac ## Install CRDs and RBAC without deploying operator

uninstall: uninstall-crds ## Uninstall CRDs and RBAC

## Development

dev-setup: ## Setup development environment
	@echo "Setting up development environment..."
	@which kind >/dev/null 2>&1 || (echo "Installing kind..." && go install sigs.k8s.io/kind@v0.20.0)
	@which kubectl >/dev/null 2>&1 || (echo "❌ kubectl is required" && exit 1)
	@which helm >/dev/null 2>&1 || (echo "❌ helm is required" && exit 1)
	@which docker >/dev/null 2>&1 || (echo "❌ docker is required" && exit 1)
	@echo "✅ Development environment ready"

create-cluster: ## Create kind cluster for development
	kind create cluster --name grpc-autoscaler --config dev/kind-config.yaml
	kubectl cluster-info --context kind-grpc-autoscaler

delete-cluster: ## Delete kind cluster
	kind delete cluster --name grpc-autoscaler

setup-prometheus: ## Setup Prometheus for metrics collection
	helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
	helm repo update
	helm upgrade --install prometheus prometheus-community/kube-prometheus-stack \
		--namespace monitoring --create-namespace \
		--set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
		--set prometheus.prometheusSpec.podMonitorSelectorNilUsesHelmValues=false

## Examples and Testing

deploy-examples: ## Deploy example gRPC services and scalers
	@echo "Deploying example applications..."
	kubectl apply -f examples/basic-grpc-scaler.yaml
	kubectl apply -f examples/advanced-microservices-scaler.yaml
	@echo "✅ Examples deployed"

load-test: ## Run load test against example services
	@echo "Running load tests..."
	kubectl apply -f examples/load-test-job.yaml
	kubectl wait --for=condition=complete --timeout=300s job/grpc-load-test
	kubectl logs job/grpc-load-test

clean-examples: ## Clean up example deployments
	kubectl delete -f examples/ --ignore-not-found=true

## Helm Chart

helm-package: ## Package Helm chart
	mkdir -p $(DIST_DIR)
	helm package charts/grpc-autoscaler -d $(DIST_DIR)

helm-install: helm-package ## Install via Helm chart
	helm upgrade --install grpc-autoscaler $(DIST_DIR)/grpc-autoscaler-*.tgz \
		--namespace $(NAMESPACE) --create-namespace \
		--set image.repository=$(IMG_REGISTRY)/$(IMG_REPOSITORY) \
		--set image.tag=$(IMG_TAG)

helm-uninstall: ## Uninstall Helm release
	helm uninstall grpc-autoscaler --namespace $(NAMESPACE)

## Maintenance

clean: ## Clean build artifacts
	rm -rf $(BUILD_DIR) $(DIST_DIR)
	rm -f $(COVERAGE_FILE) coverage.html
	cd operator && $(GOCLEAN)

fmt: ## Format Go code
	cd operator && go fmt ./...
	cd operator && go vet ./...

lint: ## Run linting
	@which golangci-lint >/dev/null 2>&1 || (echo "Installing golangci-lint..." && go install github.com/golangci/golangci-lint/cmd/golangci-lint@latest)
	cd operator && golangci-lint run

generate: ## Generate code (CRDs, mocks, etc.)
	cd operator && go generate ./...
	controller-gen crd paths="./operator/pkg/apis/..." output:crd:artifacts:config=manifests/crds/

docs: ## Generate documentation
	@echo "Generating documentation..."
	@which godoc >/dev/null 2>&1 || go install golang.org/x/tools/cmd/godoc@latest
	mkdir -p docs/api
	cd operator && godoc -http=:6060 &
	@echo "📚 API documentation available at http://localhost:6060"

## Monitoring and Debugging

logs: ## Show operator logs
	kubectl logs -f deployment/grpc-autoscaler-operator -n $(NAMESPACE)

debug: ## Debug operator (port-forward to 8080)
	kubectl port-forward deployment/grpc-autoscaler-operator 8080:8080 -n $(NAMESPACE) &
	@echo "🔍 Debug endpoint available at http://localhost:8080"

metrics: ## Show Prometheus metrics
	kubectl port-forward svc/prometheus-operated 9090:9090 -n monitoring &
	@echo "📊 Prometheus available at http://localhost:9090"

status: ## Show cluster status
	@echo "=== Cluster Info ==="
	kubectl cluster-info
	@echo "\n=== gRPC Autoscaler Status ==="
	kubectl get pods -n $(NAMESPACE)
	kubectl get grpcscaler --all-namespaces
	@echo "\n=== Recent Events ==="
	kubectl get events --sort-by=.metadata.creationTimestamp -n $(NAMESPACE) | tail -10

## CI/CD

ci-test: deps test lint ## Run CI tests
	@echo "✅ All CI tests passed"

ci-build: deps build docker-build ## Build for CI
	@echo "✅ CI build completed"

release: ci-test ci-build docker-push helm-package ## Create release
	@echo "🚀 Release $(IMG_TAG) created successfully"

## Help

help: ## Show this help message
	@echo "gRPC Event-Driven Autoscaler - Makefile Commands"
	@echo "================================================"
	@echo
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "Environment Variables:"
	@echo "  IMG_REGISTRY    = $(IMG_REGISTRY)"
	@echo "  IMG_REPOSITORY  = $(IMG_REPOSITORY)" 
	@echo "  IMG_TAG         = $(IMG_TAG)"
	@echo "  NAMESPACE       = $(NAMESPACE)"
	@echo
	@echo "Quick Start:"
	@echo "  make dev-setup     # Setup development environment"
	@echo "  make create-cluster # Create kind cluster"
	@echo "  make deploy        # Deploy to cluster"
	@echo "  make deploy-examples # Deploy example services"

.DEFAULT_GOAL := help
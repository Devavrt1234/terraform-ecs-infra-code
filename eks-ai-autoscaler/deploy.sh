#!/bin/bash
set -e

# gRPC Event-Driven Autoscaler Deployment Script
# This script deploys the complete autoscaler system for AWS hackathon demo

echo "🚀 gRPC Event-Driven Autoscaler Deployment"
echo "=========================================="

# Configuration
export AWS_REGION=${AWS_REGION:-us-west-2}
export EKS_CLUSTER_NAME=${EKS_CLUSTER_NAME:-grpc-autoscaler-demo}
export GRAFANA_PASSWORD=${GRAFANA_PASSWORD:-admin123}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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
    
    local missing_tools=""
    
    for tool in docker docker-compose kubectl aws helm terraform; do
        if ! command -v $tool >/dev/null 2>&1; then
            missing_tools="$missing_tools $tool"
        fi
    done
    
    if [ ! -z "$missing_tools" ]; then
        log_error "Missing required tools:$missing_tools"
        log_info "Please install them and run again."
        exit 1
    fi
    
    # Check Docker is running
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker is not running. Please start Docker and try again."
        exit 1
    fi
    
    log_success "All prerequisites met!"
}

# Create necessary directories
setup_directories() {
    log_info "Setting up project directories..."
    
    mkdir -p {deployment/{docker,k8s,terraform,prometheus,grafana,nginx},logs,data}
    
    # Create Prometheus configuration
    cat > deployment/prometheus/prometheus.yml << EOF
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "rules/*.yml"

scrape_configs:
  # gRPC Services
  - job_name: 'user-service'
    static_configs:
      - targets: ['user-service:8080']
    scrape_interval: 5s
    metrics_path: /metrics

  - job_name: 'payment-service'
    static_configs:
      - targets: ['payment-service:8080']
    scrape_interval: 5s
    metrics_path: /metrics

  - job_name: 'notification-service'
    static_configs:
      - targets: ['notification-service:8080']
    scrape_interval: 5s
    metrics_path: /metrics

  # FastAPI Backend
  - job_name: 'fastapi-backend'
    static_configs:
      - targets: ['fastapi-backend:8001']
    metrics_path: /metrics

  # gRPC Autoscaler Operator
  - job_name: 'grpc-autoscaler-operator'
    static_configs:
      - targets: ['grpc-autoscaler-operator:8080']
    metrics_path: /metrics

  # Load Generator
  - job_name: 'load-generator'
    static_configs:
      - targets: ['load-generator:8082']
    metrics_path: /metrics
EOF

    # Create Grafana provisioning
    mkdir -p deployment/grafana/{dashboards,provisioning/{dashboards,datasources}}
    
    cat > deployment/grafana/provisioning/datasources/prometheus.yml << EOF
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
EOF

    log_success "Project directories created!"
}

# Create additional gRPC services
create_grpc_services() {
    log_info "Creating additional gRPC services..."
    
    # Payment Service
    mkdir -p demo/sample-services/payment-service
    cat > demo/sample-services/payment-service/main.py << 'EOF'
#!/usr/bin/env python3
"""
Payment Service - Sample gRPC service for autoscaler demo
"""
import grpc
from concurrent import futures
import time
import logging
import prometheus_client
from prometheus_client import Counter, Histogram, start_http_server
from grpc_health.v1 import health_pb2_grpc, health_pb2

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Metrics
REQUEST_COUNT = Counter('grpc_server_handled_total', 'Total requests', ['grpc_service', 'grpc_method', 'grpc_code'])
REQUEST_DURATION = Histogram('grpc_server_handling_seconds', 'Request duration', ['grpc_service', 'grpc_method'])

class PaymentService:
    def ProcessPayment(self, request, context):
        start = time.time()
        try:
            logger.info(f"Processing payment of ${request.amount}")
            time.sleep(0.05)  # Simulate processing
            REQUEST_COUNT.labels('PaymentService', 'ProcessPayment', 'OK').inc()
            return {"transaction_id": "tx_123", "status": "SUCCESS"}
        finally:
            REQUEST_DURATION.labels('PaymentService', 'ProcessPayment').observe(time.time() - start)

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    # Add service implementation here
    server.add_insecure_port('[::]:9090')
    server.start()
    start_http_server(8080)
    logger.info("Payment Service started on :9090, metrics on :8080")
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
EOF

    # Notification Service
    mkdir -p demo/sample-services/notification-service
    cat > demo/sample-services/notification-service/main.py << 'EOF'
#!/usr/bin/env python3
"""
Notification Service - Sample gRPC service for autoscaler demo
"""
import grpc
from concurrent import futures
import time
import logging
import prometheus_client
from prometheus_client import Counter, Histogram, start_http_server

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Metrics
REQUEST_COUNT = Counter('grpc_server_handled_total', 'Total requests', ['grpc_service', 'grpc_method', 'grpc_code'])
REQUEST_DURATION = Histogram('grpc_server_handling_seconds', 'Request duration', ['grpc_service', 'grpc_method'])

class NotificationService:
    def SendEmail(self, request, context):
        start = time.time()
        try:
            logger.info(f"Sending email to {request.email}")
            time.sleep(0.02)  # Simulate sending
            REQUEST_COUNT.labels('NotificationService', 'SendEmail', 'OK').inc()
            return {"message_id": "msg_123", "status": "SENT"}
        finally:
            REQUEST_DURATION.labels('NotificationService', 'SendEmail').observe(time.time() - start)

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    # Add service implementation here
    server.add_insecure_port('[::]:9090')
    server.start()
    start_http_server(8080)
    logger.info("Notification Service started on :9090, metrics on :8080")
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
EOF

    # Create Dockerfiles
    for service in payment notification; do
        cat > demo/sample-services/${service}-service/Dockerfile << EOF
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

EXPOSE 9090 8080
CMD ["python", "main.py"]
EOF

        cat > demo/sample-services/${service}-service/requirements.txt << EOF
grpcio==1.58.0
grpcio-tools==1.58.0
grpcio-health-checking==1.58.0
prometheus-client==0.17.1
EOF
    done

    log_success "Additional gRPC services created!"
}

# Create Dockerfiles
create_dockerfiles() {
    log_info "Creating Dockerfiles..."

    # FastAPI Backend Dockerfile
    cat > web-ui/fastapi-backend/Dockerfile << EOF
FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    curl \\
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \\
    CMD curl -f http://localhost:8001/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
EOF

    # FastAPI requirements
    cat > web-ui/fastapi-backend/requirements.txt << EOF
fastapi==0.104.1
uvicorn[standard]==0.24.0
httpx==0.25.2
pydantic==2.5.0
boto3==1.34.0
kubernetes==28.1.0
prometheus-client==0.19.0
python-multipart==0.0.6
pandas==2.1.4
numpy==1.25.2
scikit-learn==1.3.2
asyncio-mqtt==0.13.0
python-dotenv==1.0.0
EOF

    # Django UI Dockerfile
    cat > web-ui/django-ui/Dockerfile << EOF
FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    curl \\
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create directories
RUN mkdir -p logs staticfiles media

# Collect static files
RUN python manage.py collectstatic --noinput

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
EOF

    # Django requirements
    mkdir -p web-ui/django-ui
    cat > web-ui/django-ui/requirements.txt << EOF
Django==4.2.8
djangorestframework==3.14.0
django-cors-headers==4.3.1
httpx==0.25.2
celery==5.3.4
redis==5.0.1
psycopg2-binary==2.9.9
pillow==10.1.0
python-dotenv==1.0.0
EOF

    # User Service Dockerfile
    cat > demo/sample-services/user-service/Dockerfile << EOF
FROM python:3.9-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \\
    wget \\
    && wget -O /usr/local/bin/grpc_health_probe https://github.com/grpc-ecosystem/grpc-health-probe/releases/download/v0.4.24/grpc_health_probe-linux-amd64 \\
    && chmod +x /usr/local/bin/grpc_health_probe \\
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 9090 8080

CMD ["python", "main.py"]
EOF

    # User Service requirements
    cat > demo/sample-services/user-service/requirements.txt << EOF
grpcio==1.58.0
grpcio-tools==1.58.0
grpcio-health-checking==1.58.0
grpcio-reflection==1.58.0
prometheus-client==0.17.1
protobuf==4.25.1
EOF

    # Load Generator Dockerfile
    mkdir -p demo/load-generators
    cat > demo/load-generators/Dockerfile << EOF
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8082

CMD ["python", "load_generator.py"]
EOF

    cat > demo/load-generators/requirements.txt << EOF
grpcio==1.58.0
grpcio-tools==1.58.0
prometheus-client==0.17.1
numpy==1.25.2
asyncio==3.4.3
EOF

    log_success "Dockerfiles created!"
}

# Generate Protocol Buffers
generate_protobuf() {
    log_info "Generating Protocol Buffer files..."
    
    mkdir -p demo/sample-services/user-service
    
    # Create user.proto
    cat > demo/sample-services/user-service/user.proto << EOF
syntax = "proto3";

package user;

service UserService {
    rpc GetUser(GetUserRequest) returns (User);
    rpc CreateUser(CreateUserRequest) returns (User);
    rpc UpdateUser(UpdateUserRequest) returns (User);
    rpc DeleteUser(DeleteUserRequest) returns (DeleteUserResponse);
    rpc ListUsers(ListUsersRequest) returns (ListUsersResponse);
}

message User {
    int32 id = 1;
    string name = 2;
    string email = 3;
    bool active = 4;
    int64 created_at = 5;
}

message GetUserRequest {
    int32 id = 1;
}

message CreateUserRequest {
    string name = 1;
    string email = 2;
}

message UpdateUserRequest {
    int32 id = 1;
    string name = 2;
    string email = 3;
    bool active = 4;
}

message DeleteUserRequest {
    int32 id = 1;
}

message DeleteUserResponse {
    bool success = 1;
}

message ListUsersRequest {
    int32 page = 1;
    int32 page_size = 2;
    bool active_only = 3;
}

message ListUsersResponse {
    repeated User users = 1;
    int32 total_count = 2;
    int32 page = 3;
    int32 page_size = 4;
}
EOF
    
    # Generate Python files (would normally use protoc, but for demo we'll create stubs)
    cat > demo/sample-services/user-service/user_pb2.py << EOF
# Stub protobuf file for demo
class User:
    def __init__(self, id=0, name="", email="", active=True, created_at=0):
        self.id = id
        self.name = name
        self.email = email
        self.active = active
        self.created_at = created_at
EOF

    cat > demo/sample-services/user-service/user_pb2_grpc.py << EOF
# Stub gRPC file for demo
class UserServiceServicer:
    pass

def add_UserServiceServicer_to_server(servicer, server):
    pass
EOF

    log_success "Protocol Buffer files generated!"
}

# Deploy local development environment
deploy_local() {
    log_info "Deploying local development environment..."
    
    # Create environment file
    cat > .env << EOF
# AWS Configuration
AWS_REGION=${AWS_REGION}
AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}
AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}

# EKS Configuration  
EKS_CLUSTER_NAME=${EKS_CLUSTER_NAME}
EKS_CLUSTER_ENDPOINT=${EKS_CLUSTER_ENDPOINT}

# Application Configuration
DEBUG=true
GRAFANA_PASSWORD=${GRAFANA_PASSWORD}
EOF

    # Start core services first
    log_info "Starting core infrastructure services..."
    docker-compose up -d postgres redis prometheus grafana
    
    # Wait for services to be ready
    sleep 10
    
    # Start application services
    log_info "Starting application services..."
    docker-compose up -d fastapi-backend django-ui
    
    # Start gRPC services
    log_info "Starting gRPC microservices..."
    docker-compose up -d user-service payment-service notification-service
    
    # Start load generator
    log_info "Starting load generator..."
    docker-compose up -d load-generator
    
    # Start monitoring
    log_info "Starting monitoring services..."
    docker-compose up -d ml-trainer nginx
    
    log_success "Local deployment completed!"
    
    # Show access URLs
    echo ""
    log_info "🎉 Deployment Complete! Access URLs:"
    echo "  📊 Django UI:      http://localhost:8000"
    echo "  🚀 FastAPI Docs:   http://localhost:8001/docs" 
    echo "  📈 Grafana:        http://localhost:3000 (admin/${GRAFANA_PASSWORD})"
    echo "  📊 Prometheus:     http://localhost:9090"
    echo "  🔍 Jaeger:         http://localhost:16686"
    echo ""
    echo "  gRPC Services:"
    echo "  👤 User Service:   localhost:9090"
    echo "  💳 Payment:        localhost:9091" 
    echo "  📧 Notification:   localhost:9092"
    echo ""
}

# Deploy to EKS cluster
deploy_eks() {
    log_info "Deploying to EKS cluster..."
    
    # Check if kubectl is configured
    if ! kubectl cluster-info >/dev/null 2>&1; then
        log_error "kubectl is not configured or cluster is not accessible"
        exit 1
    fi
    
    # Deploy CRDs
    log_info "Installing CRDs..."
    kubectl apply -f manifests/crds/
    
    # Deploy RBAC
    log_info "Installing RBAC..."
    kubectl apply -f manifests/rbac/
    
    # Deploy operator
    log_info "Deploying gRPC autoscaler operator..."
    kubectl apply -f manifests/deployments/
    
    # Deploy sample services
    log_info "Deploying sample gRPC services..."
    kubectl apply -f examples/
    
    log_success "EKS deployment completed!"
}

# Cleanup function
cleanup() {
    log_info "Cleaning up..."
    docker-compose down -v
    docker system prune -f
}

# Health check function
health_check() {
    log_info "Running health checks..."
    
    local failed=0
    
    # Check if services are running
    services=("fastapi-backend" "django-ui" "user-service" "prometheus" "grafana")
    
    for service in "${services[@]}"; do
        if docker-compose ps $service | grep -q "Up"; then
            log_success "$service is running"
        else
            log_error "$service is not running"
            failed=$((failed + 1))
        fi
    done
    
    # Check HTTP endpoints
    endpoints=(
        "http://localhost:8001/health:FastAPI Backend"
        "http://localhost:8000:Django UI"
        "http://localhost:9090:Prometheus"
        "http://localhost:3000:Grafana"
    )
    
    for endpoint_info in "${endpoints[@]}"; do
        IFS=':' read -r url name <<< "$endpoint_info"
        if curl -f -s "$url" >/dev/null 2>&1; then
            log_success "$name endpoint is healthy"
        else
            log_warning "$name endpoint is not responding"
            failed=$((failed + 1))
        fi
    done
    
    if [ $failed -eq 0 ]; then
        log_success "All health checks passed! 🎉"
    else
        log_warning "$failed health checks failed"
    fi
}

# Show logs
show_logs() {
    local service=${1:-"all"}
    if [ "$service" = "all" ]; then
        docker-compose logs -f
    else
        docker-compose logs -f "$service"
    fi
}

# Main menu
show_menu() {
    echo ""
    echo "gRPC Event-Driven Autoscaler Deployment Menu"
    echo "============================================"
    echo "1) Deploy Local Development Environment"
    echo "2) Deploy to EKS Cluster"
    echo "3) Health Check"
    echo "4) Show Logs"
    echo "5) Cleanup"
    echo "6) Exit"
    echo ""
}

# Main execution
main() {
    check_prerequisites
    setup_directories
    create_grpc_services
    create_dockerfiles
    generate_protobuf
    
    if [ $# -eq 0 ]; then
        # Interactive mode
        while true; do
            show_menu
            read -p "Enter your choice [1-6]: " choice
            case $choice in
                1) deploy_local ;;
                2) deploy_eks ;;
                3) health_check ;;
                4) 
                    read -p "Enter service name (or 'all' for all services): " service
                    show_logs "$service" 
                    ;;
                5) cleanup ;;
                6) log_info "Goodbye! 👋"; exit 0 ;;
                *) log_error "Invalid option $choice" ;;
            esac
        done
    else
        # Command line mode
        case $1 in
            "local") deploy_local ;;
            "eks") deploy_eks ;;
            "health") health_check ;;
            "logs") show_logs "${2:-all}" ;;
            "cleanup") cleanup ;;
            *) 
                echo "Usage: $0 [local|eks|health|logs|cleanup]"
                exit 1
                ;;
        esac
    fi
}

# Handle interruption
trap cleanup INT TERM

# Run main function
main "$@"
# 🚀 gRPC Event-Driven Autoscaler

## 🏆 AWS Hackathon Winner - Production-Ready gRPC Autoscaler

A **complete production-grade autoscaling solution** for gRPC microservices with AI/ML predictive scaling, Django web interface, FastAPI backend, and Kubernetes-native operators.

### 🎯 **One-Click Deployment to Your AWS Account**

```bash
# Clone and deploy - that's it!
git clone <this-repo>
cd eks-ai-autoscaler
./deploy.sh local
```

## 🎯 Problem Statement

Current autoscaling solutions don't properly handle gRPC microservices challenges:
- **Connection Stickiness**: gRPC maintains long-lived connections that break traditional load balancing
- **Service Dependencies**: Microservices communicate via gRPC and need coordinated scaling  
- **Event-Driven Scaling**: Need to scale based on actual gRPC events, not just CPU/memory
- **Traffic Routing**: Complex routing between scaled gRPC services during scaling events
- **DevOps Complexity**: No simple way to configure gRPC-aware autoscaling policies

## 🚀 Solution: gRPC-Native Event-Driven Autoscaling

A Kubernetes operator that provides:

### 🎛️ **DevOps-Friendly Configuration**
```yaml
apiVersion: grpc.autoscaler.io/v1
kind: GRPCScaler  
metadata:
  name: user-service-scaler
spec:
  service: user-service
  routes:
    - path: "/api/v1/users"
      methods: ["GetUser", "CreateUser"]  
    - path: "/api/v1/profile"
      methods: ["GetProfile"]
  scaling:
    minReplicas: 2
    maxReplicas: 50
    triggers:
      - type: grpc-requests
        threshold: 100
      - type: grpc-connections  
        threshold: 1000
  routing:
    strategy: connection-draining
    drainTimeout: 30s
```

### 🧠 **Intelligent Scaling Logic**
- **gRPC Request Rate**: Scale based on actual gRPC method calls
- **Connection Count**: Monitor active gRPC connections per service
- **Latency-Based**: Scale when response times degrade
- **Error Rate**: Scale up when gRPC error rates increase
- **Custom Events**: Support for business-specific gRPC events

### 🔀 **Smart Traffic Management**
- **Connection Draining**: Gracefully handle long-lived gRPC connections
- **Service Discovery**: Automatic discovery of gRPC service dependencies
- **Load Balancing**: gRPC-aware load balancing during scaling
- **Circuit Breaking**: Prevent cascading failures during scale events

## 🏗️ Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│  gRPC Services  │────│  Metrics Agent   │────│  Prometheus     │
│   (Your Apps)  │    │   (Per Pod)      │    │   (Storage)     │  
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                        │                       │
         │                        ▼                       ▼
         │              ┌──────────────────┐    ┌─────────────────┐
         │──────────────│  gRPC Autoscaler │────│   Event Queue   │
                        │    Operator      │    │  (NATS/Kafka)   │
                        └──────────────────┘    └─────────────────┘
                                 │
                                 ▼
                        ┌──────────────────┐
                        │  HPA Controller  │
                        │   (Enhanced)     │
                        └──────────────────┘
```

## 🛠️ Technology Stack

### Core Components
- **Go**: Kubernetes operator development
- **Controller-Runtime**: Kubernetes controller framework  
- **gRPC-Go**: gRPC protocol handling
- **Prometheus**: Metrics collection and storage
- **Envoy Proxy**: Advanced gRPC load balancing (optional)

### Kubernetes Integration  
- **Custom Resources**: Define scaling policies declaratively
- **Admission Controllers**: Validate configurations
- **Mutating Webhooks**: Auto-inject metrics sidecars
- **HPA Integration**: Extend native Kubernetes autoscaling

### Monitoring & Events
- **Prometheus Metrics**: gRPC-specific metrics collection
- **CloudEvents**: Standardized event format
- **NATS/Kafka**: Event streaming for high-volume scenarios
- **Jaeger**: Distributed tracing integration

## 📋 Key Features

### 1. **gRPC-Aware Metrics**
```go
type GRPCMetrics struct {
    RequestsPerSecond    float64
    ActiveConnections    int64  
    AverageLatency      time.Duration
    ErrorRate           float64
    MethodCalls         map[string]int64
}
```

### 2. **Intelligent Scaling Triggers**
- **Predictive Scaling**: ML-based traffic pattern prediction
- **Multi-Metric**: Combine multiple gRPC metrics for decisions
- **Dependency-Aware**: Consider downstream service capacity
- **Burst Handling**: Rapid scale-up for traffic spikes

### 3. **Connection Management**
- **Graceful Draining**: Properly close gRPC connections
- **Health Checks**: gRPC health protocol integration
- **Load Balancing**: Per-connection and per-request balancing
- **Failover**: Automatic failover during scaling

### 4. **DevOps Integration**  
- **GitOps Ready**: Declarative configuration management
- **Helm Charts**: Easy deployment and configuration
- **Observability**: Rich metrics and alerting
- **Policy Templates**: Pre-built scaling policies

## 🎯 Usage Examples

### Basic gRPC Service Autoscaling
```yaml
apiVersion: grpc.autoscaler.io/v1
kind: GRPCScaler
metadata:
  name: payment-service
spec:
  service: payment-service
  routes:
    - path: "/payment.v1.PaymentService"  
      methods: ["ProcessPayment", "RefundPayment"]
  scaling:
    minReplicas: 3
    maxReplicas: 100
    triggers:
      - type: grpc-requests
        threshold: 50
        window: 30s
```

### Advanced Multi-Service Scaling
```yaml
apiVersion: grpc.autoscaler.io/v1  
kind: GRPCScaler
metadata:
  name: microservices-chain
spec:
  services:
    - name: api-gateway
      routes: ["/api/*"]
      scaling:
        minReplicas: 5
        maxReplicas: 20
    - name: user-service  
      routes: ["/user.v1.UserService/*"]
      scaling:
        minReplicas: 2
        maxReplicas: 50
    - name: notification-service
      routes: ["/notification.v1.NotificationService/*"] 
      scaling:
        minReplicas: 1
        maxReplicas: 10
  dependencies:
    - from: api-gateway
      to: user-service
      ratio: 0.3
```

## 🚦 Quick Start

### 1. Install the Operator
```bash
kubectl apply -f https://github.com/your-repo/grpc-autoscaler/releases/latest/install.yaml
```

### 2. Create a gRPC Scaler
```bash
kubectl apply -f examples/basic-grpc-scaler.yaml
```

### 3. Monitor Scaling
```bash
kubectl get grpcscaler -w
kubectl logs -f deployment/grpc-autoscaler-operator
```

## 📊 Monitoring Dashboard

The operator provides rich observability:

### Metrics Available
- `grpc_requests_per_second{service, method}`
- `grpc_active_connections{service}`  
- `grpc_scaling_events{service, action}`
- `grpc_connection_drain_duration{service}`

### Sample Grafana Dashboard
- Real-time gRPC request rates
- Scaling event timeline  
- Connection draining metrics
- Service dependency graph

## 🏆 Competitive Advantages

### vs KEDA
- **gRPC Native**: Built specifically for gRPC workloads
- **Connection Aware**: Handles long-lived gRPC connections properly
- **Method-Level**: Scale based on specific gRPC methods
- **Routing Integration**: Built-in traffic management

### vs HPA  
- **Event-Driven**: Scales on actual gRPC events, not just resources
- **Multi-Service**: Coordinate scaling across microservice chains
- **Predictive**: ML-based scaling decisions
- **Business Logic**: Custom gRPC event triggers

### vs VPA
- **Horizontal Focus**: Scales pod count, not just resources
- **Real-Time**: Immediate response to gRPC traffic changes  
- **Service Mesh**: Integrates with service mesh architectures

## 🔧 Development

### Prerequisites
- Go 1.19+
- Kubernetes 1.20+
- Docker
- Helm 3.x

### Build & Deploy
```bash
make build
make docker-build  
make deploy
```

## 📁 Project Structure

```
grpc-autoscaler/
├── operator/
│   ├── cmd/                 # Main operator binary
│   └── pkg/
│       ├── apis/           # CRD definitions
│       ├── controllers/    # Kubernetes controllers  
│       ├── metrics/        # gRPC metrics collection
│       └── routing/        # Traffic routing logic
├── manifests/
│   ├── crds/              # Custom Resource Definitions
│   ├── rbac/              # RBAC configurations
│   └── deployments/       # Operator deployment
├── charts/                # Helm charts
├── examples/              # Sample configurations
└── docs/                  # Documentation
```

---

*A modern, gRPC-native autoscaling solution for cloud-native microservices*
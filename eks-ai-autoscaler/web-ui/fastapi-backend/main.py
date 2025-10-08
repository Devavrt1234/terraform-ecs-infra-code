#!/usr/bin/env python3
"""
FastAPI Backend for gRPC Event-Driven Autoscaler

This service provides REST APIs for managing gRPC autoscaler configurations,
EKS cluster connections, and AI/ML predictive scaling operations.
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path

import boto3
import uvicorn
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from kubernetes import client, config
from kubernetes.client.rest import ApiException
import yaml

# Add the AI/ML module to the path
sys.path.append(str(Path(__file__).parent.parent.parent / "ai-ml" / "models"))

try:
    from predictive_scaler import PredictiveScalingEngine
except ImportError:
    print("Warning: Could not import PredictiveScalingEngine")
    PredictiveScalingEngine = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="gRPC Autoscaler API",
    description="REST API for managing gRPC Event-Driven Autoscaler",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:8000"],  # Django frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Global variables
predictive_engine: Optional[PredictiveScalingEngine] = None
k8s_client: Optional[client.ApiClient] = None
aws_session: Optional[boto3.Session] = None

# Pydantic Models
class EKSClusterConfig(BaseModel):
    cluster_name: str = Field(..., description="Name of the EKS cluster")
    region: str = Field(..., description="AWS region")
    endpoint: str = Field(..., description="EKS cluster endpoint")
    certificate_authority: str = Field(..., description="CA certificate")
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    role_arn: Optional[str] = None

class GRPCRoute(BaseModel):
    path: str = Field(..., description="gRPC service path")
    methods: List[str] = Field(default=[], description="List of gRPC methods")
    weight: int = Field(default=100, description="Traffic weight")

class ScalingTrigger(BaseModel):
    type: str = Field(..., description="Trigger type")
    threshold: float = Field(..., description="Threshold value")
    window: str = Field(default="30s", description="Evaluation window")
    metric_name: Optional[str] = None
    query: Optional[str] = None

class ScalingConfig(BaseModel):
    min_replicas: int = Field(default=1, ge=0)
    max_replicas: int = Field(..., ge=1)
    target_deployment: Optional[str] = None
    scale_down_delay: str = Field(default="5m")
    scale_up_delay: str = Field(default="30s")
    triggers: List[ScalingTrigger] = Field(..., min_items=1)

class RoutingConfig(BaseModel):
    strategy: str = Field(default="connection-draining")
    drain_timeout: str = Field(default="30s")
    health_check_path: str = Field(default="/grpc.health.v1.Health")
    load_balancing: str = Field(default="round-robin")

class GRPCScalerRequest(BaseModel):
    name: str = Field(..., description="Name of the GRPCScaler resource")
    namespace: str = Field(default="default")
    service: str = Field(..., description="Target Kubernetes service")
    routes: List[GRPCRoute] = Field(default=[], description="gRPC routes")
    scaling: ScalingConfig
    routing: RoutingConfig = Field(default_factory=RoutingConfig)

class PredictiveScalingRequest(BaseModel):
    service_name: str
    namespace: str
    lookback_hours: int = Field(default=168, ge=1, le=720)  # Max 30 days
    retrain: bool = Field(default=False)

class ScalingPrediction(BaseModel):
    predicted_demand: float
    predicted_latency: float
    predicted_error_rate: float
    recommended_replicas: int
    current_replicas: int
    confidence: float
    reasoning: str
    timestamp: str

class ClusterStatus(BaseModel):
    connected: bool
    cluster_name: str
    region: str
    node_count: int
    namespaces: List[str]
    services: List[Dict[str, Any]]
    autoscalers: List[Dict[str, Any]]

class OperationResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())

# Authentication dependency
async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Simple token verification - in production, use proper JWT validation"""
    token = credentials.credentials
    # For demo purposes, accept any token that starts with "demo-"
    if not token.startswith("demo-"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )
    return token

# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global predictive_engine, k8s_client, aws_session
    
    logger.info("Starting gRPC Autoscaler API service...")
    
    # Initialize AI/ML engine
    if PredictiveScalingEngine:
        predictive_engine = PredictiveScalingEngine()
        logger.info("Predictive scaling engine initialized")
    
    # Initialize AWS session
    aws_session = boto3.Session()
    logger.info("AWS session initialized")
    
    logger.info("API service startup complete")

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {
            "predictive_engine": predictive_engine is not None,
            "kubernetes": k8s_client is not None,
            "aws": aws_session is not None
        }
    }

# EKS Cluster Management
@app.post("/api/v1/cluster/connect")
async def connect_cluster(
    cluster_config: EKSClusterConfig,
    token: str = Depends(verify_token)
) -> OperationResponse:
    """Connect to an EKS cluster"""
    global k8s_client
    
    try:
        logger.info(f"Connecting to EKS cluster: {cluster_config.cluster_name}")
        
        # Configure Kubernetes client
        configuration = client.Configuration()
        configuration.host = cluster_config.endpoint
        configuration.verify_ssl = True
        configuration.ssl_ca_cert = cluster_config.certificate_authority
        
        # Set up AWS authentication for EKS
        if cluster_config.role_arn:
            # Use IAM role
            sts_client = boto3.client('sts', region_name=cluster_config.region)
            response = sts_client.assume_role(
                RoleArn=cluster_config.role_arn,
                RoleSessionName='grpc-autoscaler-session'
            )
            credentials = response['Credentials']
            configuration.api_key = {"authorization": f"Bearer {credentials['SessionToken']}"}
        else:
            # Use direct credentials
            configuration.username = cluster_config.aws_access_key_id
            configuration.password = cluster_config.aws_secret_access_key
        
        # Create client
        k8s_client = client.ApiClient(configuration)
        
        # Test connection
        v1 = client.CoreV1Api(k8s_client)
        namespaces = v1.list_namespace()
        
        logger.info(f"Successfully connected to cluster with {len(namespaces.items)} namespaces")
        
        return OperationResponse(
            success=True,
            message=f"Successfully connected to EKS cluster {cluster_config.cluster_name}",
            data={
                "cluster_name": cluster_config.cluster_name,
                "namespaces": len(namespaces.items),
                "region": cluster_config.region
            }
        )
        
    except Exception as e:
        logger.error(f"Failed to connect to cluster: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/cluster/status")
async def get_cluster_status(token: str = Depends(verify_token)) -> ClusterStatus:
    """Get current cluster connection status"""
    if not k8s_client:
        raise HTTPException(status_code=400, detail="No cluster connected")
    
    try:
        v1 = client.CoreV1Api(k8s_client)
        custom_api = client.CustomObjectsApi(k8s_client)
        
        # Get namespaces
        namespaces = v1.list_namespace()
        namespace_names = [ns.metadata.name for ns in namespaces.items]
        
        # Get services
        services = []
        for ns in namespace_names[:5]:  # Limit to first 5 namespaces
            try:
                svc_list = v1.list_namespaced_service(namespace=ns)
                for svc in svc_list.items:
                    services.append({
                        "name": svc.metadata.name,
                        "namespace": svc.metadata.namespace,
                        "type": svc.spec.type,
                        "ports": [{"port": port.port, "protocol": port.protocol} for port in svc.spec.ports or []]
                    })
            except:
                continue
        
        # Get GRPCScalers
        autoscalers = []
        try:
            scalers = custom_api.list_cluster_custom_object(
                group="grpc.autoscaler.io",
                version="v1",
                plural="grpcscalers"
            )
            for scaler in scalers.get("items", []):
                autoscalers.append({
                    "name": scaler["metadata"]["name"],
                    "namespace": scaler["metadata"]["namespace"],
                    "service": scaler["spec"]["service"],
                    "current_replicas": scaler.get("status", {}).get("currentReplicas", 0),
                    "desired_replicas": scaler.get("status", {}).get("desiredReplicas", 0)
                })
        except:
            pass
        
        # Get node count
        nodes = v1.list_node()
        
        return ClusterStatus(
            connected=True,
            cluster_name="connected-cluster",  # Would get from config
            region="us-west-2",  # Would get from config
            node_count=len(nodes.items),
            namespaces=namespace_names,
            services=services,
            autoscalers=autoscalers
        )
        
    except Exception as e:
        logger.error(f"Failed to get cluster status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# GRPCScaler Management
@app.post("/api/v1/grpcscaler")
async def create_grpc_scaler(
    scaler_request: GRPCScalerRequest,
    token: str = Depends(verify_token)
) -> OperationResponse:
    """Create a new GRPCScaler resource"""
    if not k8s_client:
        raise HTTPException(status_code=400, detail="No cluster connected")
    
    try:
        custom_api = client.CustomObjectsApi(k8s_client)
        
        # Build GRPCScaler manifest
        manifest = {
            "apiVersion": "grpc.autoscaler.io/v1",
            "kind": "GRPCScaler",
            "metadata": {
                "name": scaler_request.name,
                "namespace": scaler_request.namespace
            },
            "spec": {
                "service": scaler_request.service,
                "routes": [route.dict() for route in scaler_request.routes],
                "scaling": scaler_request.scaling.dict(),
                "routing": scaler_request.routing.dict()
            }
        }
        
        # Create the resource
        result = custom_api.create_namespaced_custom_object(
            group="grpc.autoscaler.io",
            version="v1",
            namespace=scaler_request.namespace,
            plural="grpcscalers",
            body=manifest
        )
        
        logger.info(f"Created GRPCScaler {scaler_request.name} in namespace {scaler_request.namespace}")
        
        return OperationResponse(
            success=True,
            message=f"GRPCScaler {scaler_request.name} created successfully",
            data={"name": result["metadata"]["name"], "namespace": result["metadata"]["namespace"]}
        )
        
    except Exception as e:
        logger.error(f"Failed to create GRPCScaler: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/grpcscaler/{namespace}/{name}")
async def get_grpc_scaler(
    namespace: str,
    name: str,
    token: str = Depends(verify_token)
) -> Dict[str, Any]:
    """Get a specific GRPCScaler resource"""
    if not k8s_client:
        raise HTTPException(status_code=400, detail="No cluster connected")
    
    try:
        custom_api = client.CustomObjectsApi(k8s_client)
        
        scaler = custom_api.get_namespaced_custom_object(
            group="grpc.autoscaler.io",
            version="v1",
            namespace=namespace,
            plural="grpcscalers",
            name=name
        )
        
        return scaler
        
    except ApiException as e:
        if e.status == 404:
            raise HTTPException(status_code=404, detail=f"GRPCScaler {name} not found")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/grpcscaler")
async def list_grpc_scalers(
    namespace: Optional[str] = None,
    token: str = Depends(verify_token)
) -> List[Dict[str, Any]]:
    """List GRPCScaler resources"""
    if not k8s_client:
        raise HTTPException(status_code=400, detail="No cluster connected")
    
    try:
        custom_api = client.CustomObjectsApi(k8s_client)
        
        if namespace:
            result = custom_api.list_namespaced_custom_object(
                group="grpc.autoscaler.io",
                version="v1",
                namespace=namespace,
                plural="grpcscalers"
            )
        else:
            result = custom_api.list_cluster_custom_object(
                group="grpc.autoscaler.io",
                version="v1",
                plural="grpcscalers"
            )
        
        return result.get("items", [])
        
    except Exception as e:
        logger.error(f"Failed to list GRPCScalers: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/v1/grpcscaler/{namespace}/{name}")
async def delete_grpc_scaler(
    namespace: str,
    name: str,
    token: str = Depends(verify_token)
) -> OperationResponse:
    """Delete a GRPCScaler resource"""
    if not k8s_client:
        raise HTTPException(status_code=400, detail="No cluster connected")
    
    try:
        custom_api = client.CustomObjectsApi(k8s_client)
        
        custom_api.delete_namespaced_custom_object(
            group="grpc.autoscaler.io",
            version="v1",
            namespace=namespace,
            plural="grpcscalers",
            name=name
        )
        
        logger.info(f"Deleted GRPCScaler {name} from namespace {namespace}")
        
        return OperationResponse(
            success=True,
            message=f"GRPCScaler {name} deleted successfully"
        )
        
    except ApiException as e:
        if e.status == 404:
            raise HTTPException(status_code=404, detail=f"GRPCScaler {name} not found")
        raise HTTPException(status_code=500, detail=str(e))

# Predictive Scaling APIs
@app.post("/api/v1/ml/train")
async def train_predictive_model(
    request: PredictiveScalingRequest,
    background_tasks: BackgroundTasks,
    token: str = Depends(verify_token)
) -> OperationResponse:
    """Train ML models for predictive scaling"""
    if not predictive_engine:
        raise HTTPException(status_code=500, detail="Predictive scaling engine not available")
    
    async def train_model():
        try:
            logger.info(f"Training model for {request.namespace}/{request.service_name}")
            metrics = await predictive_engine.train_models(
                request.service_name, 
                request.namespace, 
                request.lookback_hours
            )
            logger.info(f"Model training completed with metrics: {metrics}")
        except Exception as e:
            logger.error(f"Model training failed: {e}")
    
    # Run training in background
    background_tasks.add_task(train_model)
    
    return OperationResponse(
        success=True,
        message=f"Model training started for {request.service_name}",
        data={"service": request.service_name, "namespace": request.namespace}
    )

@app.post("/api/v1/ml/predict")
async def predict_scaling(
    service_name: str,
    namespace: str,
    token: str = Depends(verify_token)
) -> ScalingPrediction:
    """Get scaling prediction for a service"""
    if not predictive_engine:
        raise HTTPException(status_code=500, detail="Predictive scaling engine not available")
    
    if not k8s_client:
        raise HTTPException(status_code=400, detail="No cluster connected")
    
    try:
        # Get current metrics (simplified for demo)
        current_metrics = {
            "requests_per_second": 85.3,
            "active_connections": 950,
            "latency_p50": 42.1,
            "cpu_usage": 68.5,
            "memory_usage": 72.1,
            "current_replicas": 4,
            "requests_per_second_trend_1h": 78.9,
            "requests_per_second_trend_6h": 71.2,
            "active_connections_trend_1h": 890,
            "active_connections_trend_6h": 820,
            "latency_p50_trend_1h": 39.8,
            "requests_per_second_lag_1": 82.1,
            "requests_per_second_lag_12": 75.3,
            "rps_per_replica": 21.3,
            "connections_per_rps": 11.1
        }
        
        prediction = await predictive_engine.predict_scaling_need(
            service_name, namespace, current_metrics, 60
        )
        
        return ScalingPrediction(**prediction)
        
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/ml/feature-importance/{namespace}/{service_name}")
async def get_feature_importance(
    namespace: str,
    service_name: str,
    token: str = Depends(verify_token)
) -> Dict[str, float]:
    """Get feature importance from trained models"""
    if not predictive_engine:
        raise HTTPException(status_code=500, detail="Predictive scaling engine not available")
    
    try:
        importance = await predictive_engine.get_feature_importance(service_name, namespace)
        return importance
        
    except Exception as e:
        logger.error(f"Failed to get feature importance: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Terraform/Infrastructure APIs
@app.post("/api/v1/terraform/plan")
async def terraform_plan(
    config: Dict[str, Any],
    token: str = Depends(verify_token)
) -> OperationResponse:
    """Generate Terraform plan for infrastructure"""
    try:
        # In a real implementation, this would generate actual Terraform files
        # For demo, we'll simulate the plan output
        
        plan_output = {
            "resources_to_add": 5,
            "resources_to_change": 2,
            "resources_to_destroy": 0,
            "estimated_cost": "$45.30/month",
            "plan_summary": [
                "aws_eks_cluster.main",
                "aws_eks_node_group.main", 
                "kubernetes_deployment.grpc-autoscaler",
                "kubernetes_service.grpc-autoscaler",
                "aws_iam_role.grpc-autoscaler"
            ]
        }
        
        return OperationResponse(
            success=True,
            message="Terraform plan generated successfully",
            data=plan_output
        )
        
    except Exception as e:
        logger.error(f"Terraform plan failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/terraform/apply")
async def terraform_apply(
    auto_approve: bool = False,
    token: str = Depends(verify_token)
) -> OperationResponse:
    """Apply Terraform configuration"""
    try:
        if not auto_approve:
            return OperationResponse(
                success=False,
                message="Manual approval required. Set auto_approve=true to proceed."
            )
        
        # Simulate terraform apply
        await asyncio.sleep(2)  # Simulate deployment time
        
        return OperationResponse(
            success=True,
            message="Infrastructure deployed successfully",
            data={"deployment_id": "deploy-123", "status": "completed"}
        )
        
    except Exception as e:
        logger.error(f"Terraform apply failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Monitoring and Metrics
@app.get("/api/v1/metrics/services")
async def get_service_metrics(
    namespace: Optional[str] = None,
    token: str = Depends(verify_token)
) -> Dict[str, Any]:
    """Get metrics for gRPC services"""
    try:
        # Simulate metrics from Prometheus
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "services": [
                {
                    "name": "user-service",
                    "namespace": "default",
                    "requests_per_second": 85.3,
                    "active_connections": 950,
                    "average_latency_ms": 42.1,
                    "error_rate": 1.2,
                    "current_replicas": 4,
                    "cpu_usage": 68.5,
                    "memory_usage": 72.1
                },
                {
                    "name": "payment-service", 
                    "namespace": "default",
                    "requests_per_second": 156.7,
                    "active_connections": 1820,
                    "average_latency_ms": 38.9,
                    "error_rate": 0.8,
                    "current_replicas": 7,
                    "cpu_usage": 74.2,
                    "memory_usage": 66.8
                }
            ]
        }
        
        if namespace:
            metrics["services"] = [s for s in metrics["services"] if s["namespace"] == namespace]
        
        return metrics
        
    except Exception as e:
        logger.error(f"Failed to get service metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/metrics/scaling-events")
async def get_scaling_events(
    namespace: Optional[str] = None,
    service: Optional[str] = None,
    hours: int = 24,
    token: str = Depends(verify_token)
) -> Dict[str, Any]:
    """Get recent scaling events"""
    try:
        # Simulate scaling events
        events = []
        base_time = datetime.now()
        
        for i in range(10):
            events.append({
                "timestamp": (base_time - timedelta(hours=i*2)).isoformat(),
                "service": "user-service",
                "namespace": "default",
                "action": "scale-up" if i % 2 == 0 else "scale-down",
                "from_replicas": 3 + (i % 3),
                "to_replicas": 4 + (i % 3),
                "reason": "High request rate" if i % 2 == 0 else "Low traffic",
                "confidence": 0.85 + (i % 3) * 0.05
            })
        
        if namespace:
            events = [e for e in events if e["namespace"] == namespace]
        if service:
            events = [e for e in events if e["service"] == service]
        
        return {"events": events[:hours//2]}  # Limit based on hours
        
    except Exception as e:
        logger.error(f"Failed to get scaling events: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Configuration and Templates
@app.get("/api/v1/templates/grpcscaler")
async def get_grpcscaler_templates() -> Dict[str, Any]:
    """Get GRPCScaler configuration templates"""
    return {
        "basic": {
            "name": "basic-grpc-scaler",
            "namespace": "default", 
            "service": "my-service",
            "routes": [
                {
                    "path": "/service.v1.ServiceName",
                    "methods": ["GetSomething", "CreateSomething"],
                    "weight": 100
                }
            ],
            "scaling": {
                "min_replicas": 2,
                "max_replicas": 10,
                "triggers": [
                    {
                        "type": "grpc-requests",
                        "threshold": 100,
                        "window": "30s"
                    }
                ]
            }
        },
        "advanced": {
            "name": "advanced-grpc-scaler",
            "namespace": "default",
            "service": "my-service", 
            "routes": [
                {
                    "path": "/service.v1.ServiceName",
                    "methods": ["*"],
                    "weight": 100
                }
            ],
            "scaling": {
                "min_replicas": 3,
                "max_replicas": 50,
                "scale_down_delay": "10m",
                "scale_up_delay": "15s",
                "triggers": [
                    {
                        "type": "grpc-requests",
                        "threshold": 200,
                        "window": "15s"
                    },
                    {
                        "type": "grpc-latency",
                        "threshold": 200,
                        "window": "30s"
                    },
                    {
                        "type": "grpc-errors",
                        "threshold": 5,
                        "window": "30s"
                    }
                ]
            },
            "routing": {
                "strategy": "connection-draining",
                "drain_timeout": "45s",
                "load_balancing": "least-connections"
            }
        }
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0", 
        port=8001,
        reload=True,
        log_level="info"
    )
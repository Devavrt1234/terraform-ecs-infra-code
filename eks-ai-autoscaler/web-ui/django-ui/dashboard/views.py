"""
Django views for gRPC Autoscaler Dashboard

Provides web interface with auto-approve, ask, and plan functionality
for managing gRPC autoscaler configurations and EKS clusters.
"""

import json
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional

import httpx
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

# FastAPI Backend Client
class FastAPIClient:
    """Client for communicating with FastAPI backend"""
    
    def __init__(self):
        self.base_url = settings.FASTAPI_BACKEND_URL
        self.auth_token = settings.FASTAPI_AUTH_TOKEN
        self.headers = {
            'Authorization': f'Bearer {self.auth_token}',
            'Content-Type': 'application/json'
        }
    
    async def get(self, endpoint: str, params: Dict = None) -> Dict[str, Any]:
        """Make GET request to FastAPI backend"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}{endpoint}",
                headers=self.headers,
                params=params or {}
            )
            response.raise_for_status()
            return response.json()
    
    async def post(self, endpoint: str, data: Dict = None) -> Dict[str, Any]:
        """Make POST request to FastAPI backend"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}{endpoint}",
                headers=self.headers,
                json=data or {}
            )
            response.raise_for_status()
            return response.json()
    
    async def delete(self, endpoint: str) -> Dict[str, Any]:
        """Make DELETE request to FastAPI backend"""
        async with httpx.AsyncClient() as client:
            response = await client.delete(
                f"{self.base_url}{endpoint}",
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()

# Initialize client
api_client = FastAPIClient()

def dashboard_home(request):
    """Main dashboard view"""
    context = {
        'page_title': 'gRPC Autoscaler Dashboard',
        'eks_connected': cache.get('eks_connected', False),
        'cluster_name': cache.get('cluster_name', 'Not connected'),
    }
    return render(request, 'dashboard/home.html', context)

async def get_cluster_status_async():
    """Get cluster status from FastAPI backend"""
    try:
        status = await api_client.get('/api/v1/cluster/status')
        cache.set('eks_connected', status.get('connected', False), 300)
        cache.set('cluster_name', status.get('cluster_name', 'Unknown'), 300)
        return status
    except Exception as e:
        logger.error(f"Failed to get cluster status: {e}")
        return {'connected': False, 'error': str(e)}

def cluster_status(request):
    """EKS cluster status view"""
    try:
        # Run async function in sync context
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        status = loop.run_until_complete(get_cluster_status_async())
        
        context = {
            'page_title': 'EKS Cluster Status',
            'status': status,
        }
        return render(request, 'dashboard/cluster_status.html', context)
    except Exception as e:
        messages.error(request, f"Error getting cluster status: {e}")
        return redirect('dashboard_home')

def connect_cluster(request):
    """Connect to EKS cluster view"""
    if request.method == 'POST':
        try:
            cluster_config = {
                'cluster_name': request.POST.get('cluster_name'),
                'region': request.POST.get('region'),
                'endpoint': request.POST.get('endpoint'),
                'certificate_authority': request.POST.get('certificate_authority'),
                'aws_access_key_id': request.POST.get('aws_access_key_id'),
                'aws_secret_access_key': request.POST.get('aws_secret_access_key'),
                'role_arn': request.POST.get('role_arn'),
            }
            
            # Remove empty values
            cluster_config = {k: v for k, v in cluster_config.items() if v}
            
            # Connect via FastAPI backend
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                api_client.post('/api/v1/cluster/connect', cluster_config)
            )
            
            if result.get('success'):
                messages.success(request, result.get('message', 'Connected successfully'))
                return redirect('cluster_status')
            else:
                messages.error(request, result.get('message', 'Connection failed'))
                
        except Exception as e:
            messages.error(request, f"Connection error: {e}")
    
    # Pre-fill form with environment variables
    context = {
        'page_title': 'Connect EKS Cluster',
        'default_values': {
            'cluster_name': settings.EKS_CLUSTER_NAME or '',
            'region': settings.EKS_CLUSTER_REGION or '',
            'endpoint': settings.EKS_CLUSTER_ENDPOINT or '',
        }
    }
    return render(request, 'dashboard/connect_cluster.html', context)

def grpcscaler_list(request):
    """List all GRPCScaler resources"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        scalers = loop.run_until_complete(
            api_client.get('/api/v1/grpcscaler')
        )
        
        context = {
            'page_title': 'gRPC Autoscalers',
            'scalers': scalers,
        }
        return render(request, 'dashboard/grpcscaler_list.html', context)
    except Exception as e:
        messages.error(request, f"Error listing autoscalers: {e}")
        return redirect('dashboard_home')

def grpcscaler_create(request):
    """Create new GRPCScaler resource"""
    if request.method == 'POST':
        try:
            # Parse form data
            scaler_data = {
                'name': request.POST.get('name'),
                'namespace': request.POST.get('namespace', 'default'),
                'service': request.POST.get('service'),
                'routes': json.loads(request.POST.get('routes', '[]')),
                'scaling': {
                    'min_replicas': int(request.POST.get('min_replicas', 1)),
                    'max_replicas': int(request.POST.get('max_replicas', 10)),
                    'scale_down_delay': request.POST.get('scale_down_delay', '5m'),
                    'scale_up_delay': request.POST.get('scale_up_delay', '30s'),
                    'triggers': json.loads(request.POST.get('triggers', '[]')),
                },
                'routing': {
                    'strategy': request.POST.get('strategy', 'connection-draining'),
                    'drain_timeout': request.POST.get('drain_timeout', '30s'),
                    'health_check_path': request.POST.get('health_check_path', '/grpc.health.v1.Health'),
                    'load_balancing': request.POST.get('load_balancing', 'round-robin'),
                }
            }
            
            # Create via FastAPI backend
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                api_client.post('/api/v1/grpcscaler', scaler_data)
            )
            
            if result.get('success'):
                messages.success(request, result.get('message', 'Autoscaler created successfully'))
                return redirect('grpcscaler_list')
            else:
                messages.error(request, result.get('message', 'Creation failed'))
                
        except Exception as e:
            messages.error(request, f"Creation error: {e}")
    
    # Get templates for the form
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        templates = loop.run_until_complete(
            api_client.get('/api/v1/templates/grpcscaler')
        )
    except Exception as e:
        logger.warning(f"Could not load templates: {e}")
        templates = {}
    
    context = {
        'page_title': 'Create gRPC Autoscaler',
        'templates': templates,
    }
    return render(request, 'dashboard/grpcscaler_create.html', context)

def grpcscaler_detail(request, namespace, name):
    """View GRPCScaler details"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        scaler = loop.run_until_complete(
            api_client.get(f'/api/v1/grpcscaler/{namespace}/{name}')
        )
        
        # Get scaling events
        events = loop.run_until_complete(
            api_client.get(f'/api/v1/metrics/scaling-events', {
                'namespace': namespace,
                'service': name,
                'hours': 24
            })
        )
        
        context = {
            'page_title': f'Autoscaler: {name}',
            'scaler': scaler,
            'events': events.get('events', []),
        }
        return render(request, 'dashboard/grpcscaler_detail.html', context)
    except Exception as e:
        messages.error(request, f"Error loading autoscaler details: {e}")
        return redirect('grpcscaler_list')

def grpcscaler_delete(request, namespace, name):
    """Delete GRPCScaler resource"""
    if request.method == 'POST':
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                api_client.delete(f'/api/v1/grpcscaler/{namespace}/{name}')
            )
            
            if result.get('success'):
                messages.success(request, result.get('message', 'Autoscaler deleted successfully'))
            else:
                messages.error(request, result.get('message', 'Deletion failed'))
                
        except Exception as e:
            messages.error(request, f"Deletion error: {e}")
    
    return redirect('grpcscaler_list')

def predictive_scaling(request):
    """Predictive scaling dashboard"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Get service metrics
        metrics = loop.run_until_complete(
            api_client.get('/api/v1/metrics/services')
        )
        
        context = {
            'page_title': 'Predictive Scaling',
            'services': metrics.get('services', []),
            'timestamp': metrics.get('timestamp'),
        }
        return render(request, 'dashboard/predictive_scaling.html', context)
    except Exception as e:
        messages.error(request, f"Error loading predictive scaling data: {e}")
        return redirect('dashboard_home')

def train_model(request):
    """Train ML model for predictive scaling"""
    if request.method == 'POST':
        try:
            service_name = request.POST.get('service_name')
            namespace = request.POST.get('namespace', 'default')
            lookback_hours = int(request.POST.get('lookback_hours', 168))
            
            training_request = {
                'service_name': service_name,
                'namespace': namespace,
                'lookback_hours': lookback_hours,
                'retrain': True
            }
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                api_client.post('/api/v1/ml/train', training_request)
            )
            
            if result.get('success'):
                messages.success(request, result.get('message', 'Model training started'))
            else:
                messages.error(request, result.get('message', 'Training failed'))
                
        except Exception as e:
            messages.error(request, f"Training error: {e}")
    
    return redirect('predictive_scaling')

def get_prediction(request, service_name, namespace):
    """Get scaling prediction for a service"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        prediction = loop.run_until_complete(
            api_client.post(f'/api/v1/ml/predict?service_name={service_name}&namespace={namespace}')
        )
        
        return JsonResponse(prediction)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

# Infrastructure Management Views

def terraform_plan(request):
    """Generate Terraform plan"""
    if request.method == 'POST':
        try:
            # Get infrastructure configuration from form
            config = {
                'cluster_name': request.POST.get('cluster_name'),
                'region': request.POST.get('region'),
                'node_group_size': request.POST.get('node_group_size', 3),
                'instance_type': request.POST.get('instance_type', 't3.medium'),
            }
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                api_client.post('/api/v1/terraform/plan', config)
            )
            
            if result.get('success'):
                # Store plan in session for approval workflow
                request.session['terraform_plan'] = result.get('data')
                request.session['terraform_config'] = config
                messages.success(request, result.get('message', 'Plan generated successfully'))
                return redirect('terraform_approve')
            else:
                messages.error(request, result.get('message', 'Plan generation failed'))
                
        except Exception as e:
            messages.error(request, f"Plan error: {e}")
    
    context = {
        'page_title': 'Infrastructure Planning',
        'default_values': {
            'cluster_name': settings.EKS_CLUSTER_NAME or 'grpc-autoscaler-cluster',
            'region': settings.AWS_REGION or 'us-west-2',
        }
    }
    return render(request, 'dashboard/terraform_plan.html', context)

def terraform_approve(request):
    """Terraform approval workflow with auto-approve, ask, plan buttons"""
    plan_data = request.session.get('terraform_plan')
    config = request.session.get('terraform_config')
    
    if not plan_data:
        messages.error(request, 'No plan available. Please generate a plan first.')
        return redirect('terraform_plan')
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'auto_approve':
            # Auto-approve and apply
            return terraform_apply_internal(request, auto_approve=True)
        elif action == 'ask':
            # Show confirmation dialog
            messages.info(request, 'Please review the plan and confirm your decision.')
            return render(request, 'dashboard/terraform_approve.html', {
                'page_title': 'Confirm Infrastructure Changes',
                'plan_data': plan_data,
                'config': config,
                'show_confirmation': True,
            })
        elif action == 'plan_only':
            # Just show the plan
            messages.info(request, 'Plan generated. No changes will be applied.')
            return render(request, 'dashboard/terraform_approve.html', {
                'page_title': 'Infrastructure Plan',
                'plan_data': plan_data,
                'config': config,
                'plan_only': True,
            })
        elif action == 'confirm_apply':
            # User confirmed, apply changes
            return terraform_apply_internal(request, auto_approve=False)
        elif action == 'cancel':
            # Cancel operation
            request.session.pop('terraform_plan', None)
            request.session.pop('terraform_config', None)
            messages.info(request, 'Operation cancelled.')
            return redirect('terraform_plan')
    
    context = {
        'page_title': 'Review Infrastructure Plan',
        'plan_data': plan_data,
        'config': config,
    }
    return render(request, 'dashboard/terraform_approve.html', context)

def terraform_apply_internal(request, auto_approve=False):
    """Internal function to apply Terraform configuration"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(
            api_client.post(f'/api/v1/terraform/apply?auto_approve={auto_approve}')
        )
        
        if result.get('success'):
            messages.success(request, result.get('message', 'Infrastructure deployed successfully'))
            # Clear session data
            request.session.pop('terraform_plan', None)
            request.session.pop('terraform_config', None)
        else:
            messages.error(request, result.get('message', 'Deployment failed'))
        
        return redirect('dashboard_home')
        
    except Exception as e:
        messages.error(request, f"Deployment error: {e}")
        return redirect('terraform_approve')

def metrics_dashboard(request):
    """Metrics and monitoring dashboard"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Get service metrics
        metrics = loop.run_until_complete(
            api_client.get('/api/v1/metrics/services')
        )
        
        # Get scaling events
        events = loop.run_until_complete(
            api_client.get('/api/v1/metrics/scaling-events', {'hours': 24})
        )
        
        context = {
            'page_title': 'Metrics Dashboard',
            'services': metrics.get('services', []),
            'events': events.get('events', []),
            'timestamp': metrics.get('timestamp'),
        }
        return render(request, 'dashboard/metrics_dashboard.html', context)
    except Exception as e:
        messages.error(request, f"Error loading metrics: {e}")
        return redirect('dashboard_home')

# API Endpoints for AJAX requests

@csrf_exempt
@require_http_methods(["GET"])
def api_cluster_health(request):
    """API endpoint for cluster health check"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        health = loop.run_until_complete(
            api_client.get('/health')
        )
        return JsonResponse(health)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
@require_http_methods(["GET"])
def api_service_metrics(request):
    """API endpoint for real-time service metrics"""
    try:
        namespace = request.GET.get('namespace')
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        metrics = loop.run_until_complete(
            api_client.get('/api/v1/metrics/services', {'namespace': namespace})
        )
        return JsonResponse(metrics)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
@require_http_methods(["GET"])
def api_scaling_events(request):
    """API endpoint for recent scaling events"""
    try:
        namespace = request.GET.get('namespace')
        service = request.GET.get('service')
        hours = int(request.GET.get('hours', 24))
        
        params = {'hours': hours}
        if namespace:
            params['namespace'] = namespace
        if service:
            params['service'] = service
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        events = loop.run_until_complete(
            api_client.get('/api/v1/metrics/scaling-events', params)
        )
        return JsonResponse(events)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
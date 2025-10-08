#!/usr/bin/env python3
"""
Sample gRPC User Service for demonstrating the gRPC Event-Driven Autoscaler

This service implements a simple user management gRPC API with built-in metrics
collection and health checks for testing the autoscaler functionality.
"""

import asyncio
import logging
import random
import time
from concurrent import futures
from typing import Dict, Any

import grpc
from grpc_health.v1 import health, health_pb2, health_pb2_grpc
from grpc_reflection.v1alpha import reflection
import prometheus_client
from prometheus_client import Counter, Histogram, Gauge, generate_latest
import user_pb2
import user_pb2_grpc

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Prometheus metrics
REQUEST_COUNT = Counter(
    'grpc_server_handled_total',
    'Total number of gRPC requests handled',
    ['grpc_service', 'grpc_method', 'grpc_code']
)

REQUEST_DURATION = Histogram(
    'grpc_server_handling_seconds',
    'Time spent handling gRPC requests',
    ['grpc_service', 'grpc_method']
)

ACTIVE_CONNECTIONS = Gauge(
    'grpc_server_connections_active',
    'Number of active gRPC connections',
    ['grpc_service']
)

CURRENT_USERS = Gauge(
    'user_service_current_users',
    'Current number of users in the system'
)

class UserService(user_pb2_grpc.UserServiceServicer):
    """Sample User Service implementation"""
    
    def __init__(self):
        self.users = {}  # In-memory user storage
        self.user_id_counter = 1
        self.request_delay_enabled = False  # For load testing
        self.error_rate = 0.0  # Configurable error rate for testing
        
        # Initialize with some sample data
        self._initialize_sample_data()
        
        # Update Prometheus gauge
        CURRENT_USERS.set(len(self.users))
    
    def _initialize_sample_data(self):
        """Initialize with sample users"""
        sample_users = [
            {"name": "Alice Johnson", "email": "alice@example.com", "active": True},
            {"name": "Bob Smith", "email": "bob@example.com", "active": True},
            {"name": "Carol Williams", "email": "carol@example.com", "active": False},
            {"name": "David Brown", "email": "david@example.com", "active": True},
            {"name": "Eva Davis", "email": "eva@example.com", "active": True},
        ]
        
        for user_data in sample_users:
            user = user_pb2.User(
                id=self.user_id_counter,
                name=user_data["name"],
                email=user_data["email"],
                active=user_data["active"],
                created_at=int(time.time())
            )
            self.users[self.user_id_counter] = user
            self.user_id_counter += 1
    
    def _simulate_processing_time(self):
        """Simulate realistic processing time and errors for testing"""
        # Simulate processing delay
        if self.request_delay_enabled:
            delay = random.uniform(0.01, 0.1)  # 10-100ms delay
            time.sleep(delay)
        
        # Simulate random errors based on configured error rate
        if random.random() < self.error_rate:
            raise grpc.RpcError("Simulated service error for testing")
    
    def GetUser(self, request, context):
        """Get a user by ID"""
        start_time = time.time()
        
        try:
            self._simulate_processing_time()
            
            if request.id not in self.users:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'User with ID {request.id} not found')
                REQUEST_COUNT.labels(
                    grpc_service='UserService',
                    grpc_method='GetUser',
                    grpc_code='NOT_FOUND'
                ).inc()
                return user_pb2.User()
            
            user = self.users[request.id]
            
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='GetUser',
                grpc_code='OK'
            ).inc()
            
            logger.info(f"Retrieved user: {user.name} (ID: {user.id})")
            return user
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='GetUser',
                grpc_code='INTERNAL'
            ).inc()
            return user_pb2.User()
        finally:
            duration = time.time() - start_time
            REQUEST_DURATION.labels(
                grpc_service='UserService',
                grpc_method='GetUser'
            ).observe(duration)
    
    def CreateUser(self, request, context):
        """Create a new user"""
        start_time = time.time()
        
        try:
            self._simulate_processing_time()
            
            # Validate request
            if not request.name or not request.email:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Name and email are required')
                REQUEST_COUNT.labels(
                    grpc_service='UserService',
                    grpc_method='CreateUser',
                    grpc_code='INVALID_ARGUMENT'
                ).inc()
                return user_pb2.User()
            
            # Check if email already exists
            for user in self.users.values():
                if user.email == request.email:
                    context.set_code(grpc.StatusCode.ALREADY_EXISTS)
                    context.set_details(f'User with email {request.email} already exists')
                    REQUEST_COUNT.labels(
                        grpc_service='UserService',
                        grpc_method='CreateUser',
                        grpc_code='ALREADY_EXISTS'
                    ).inc()
                    return user_pb2.User()
            
            # Create new user
            user = user_pb2.User(
                id=self.user_id_counter,
                name=request.name,
                email=request.email,
                active=True,
                created_at=int(time.time())
            )
            
            self.users[self.user_id_counter] = user
            self.user_id_counter += 1
            
            # Update metrics
            CURRENT_USERS.set(len(self.users))
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='CreateUser',
                grpc_code='OK'
            ).inc()
            
            logger.info(f"Created user: {user.name} (ID: {user.id})")
            return user
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='CreateUser',
                grpc_code='INTERNAL'
            ).inc()
            return user_pb2.User()
        finally:
            duration = time.time() - start_time
            REQUEST_DURATION.labels(
                grpc_service='UserService',
                grpc_method='CreateUser'
            ).observe(duration)
    
    def UpdateUser(self, request, context):
        """Update an existing user"""
        start_time = time.time()
        
        try:
            self._simulate_processing_time()
            
            if request.id not in self.users:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'User with ID {request.id} not found')
                REQUEST_COUNT.labels(
                    grpc_service='UserService',
                    grpc_method='UpdateUser',
                    grpc_code='NOT_FOUND'
                ).inc()
                return user_pb2.User()
            
            # Update user fields
            user = self.users[request.id]
            if request.name:
                user.name = request.name
            if request.email:
                user.email = request.email
            user.active = request.active
            
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='UpdateUser',
                grpc_code='OK'
            ).inc()
            
            logger.info(f"Updated user: {user.name} (ID: {user.id})")
            return user
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='UpdateUser',
                grpc_code='INTERNAL'
            ).inc()
            return user_pb2.User()
        finally:
            duration = time.time() - start_time
            REQUEST_DURATION.labels(
                grpc_service='UserService',
                grpc_method='UpdateUser'
            ).observe(duration)
    
    def DeleteUser(self, request, context):
        """Delete a user by ID"""
        start_time = time.time()
        
        try:
            self._simulate_processing_time()
            
            if request.id not in self.users:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'User with ID {request.id} not found')
                REQUEST_COUNT.labels(
                    grpc_service='UserService',
                    grpc_method='DeleteUser',
                    grpc_code='NOT_FOUND'
                ).inc()
                return user_pb2.DeleteUserResponse(success=False)
            
            # Delete user
            deleted_user = self.users.pop(request.id)
            CURRENT_USERS.set(len(self.users))
            
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='DeleteUser',
                grpc_code='OK'
            ).inc()
            
            logger.info(f"Deleted user: {deleted_user.name} (ID: {deleted_user.id})")
            return user_pb2.DeleteUserResponse(success=True)
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='DeleteUser',
                grpc_code='INTERNAL'
            ).inc()
            return user_pb2.DeleteUserResponse(success=False)
        finally:
            duration = time.time() - start_time
            REQUEST_DURATION.labels(
                grpc_service='UserService',
                grpc_method='DeleteUser'
            ).observe(duration)
    
    def ListUsers(self, request, context):
        """List users with pagination"""
        start_time = time.time()
        
        try:
            self._simulate_processing_time()
            
            # Apply pagination
            page_size = request.page_size if request.page_size > 0 else 10
            page = request.page if request.page > 0 else 1
            start_index = (page - 1) * page_size
            
            users_list = list(self.users.values())
            
            # Apply filtering
            if request.active_only:
                users_list = [u for u in users_list if u.active]
            
            total_users = len(users_list)
            paginated_users = users_list[start_index:start_index + page_size]
            
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='ListUsers',
                grpc_code='OK'
            ).inc()
            
            logger.info(f"Listed {len(paginated_users)} users (page {page})")
            return user_pb2.ListUsersResponse(
                users=paginated_users,
                total_count=total_users,
                page=page,
                page_size=page_size
            )
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            REQUEST_COUNT.labels(
                grpc_service='UserService',
                grpc_method='ListUsers',
                grpc_code='INTERNAL'
            ).inc()
            return user_pb2.ListUsersResponse()
        finally:
            duration = time.time() - start_time
            REQUEST_DURATION.labels(
                grpc_service='UserService',
                grpc_method='ListUsers'
            ).observe(duration)

class HealthChecker(health_pb2_grpc.HealthServicer):
    """gRPC Health Checker implementation"""
    
    def __init__(self):
        self.service_status = {
            '': health_pb2.HealthCheckResponse.SERVING,
            'UserService': health_pb2.HealthCheckResponse.SERVING,
        }
    
    def Check(self, request, context):
        status = self.service_status.get(
            request.service,
            health_pb2.HealthCheckResponse.UNKNOWN
        )
        return health_pb2.HealthCheckResponse(status=status)
    
    def Watch(self, request, context):
        # Simple implementation - just return current status
        status = self.service_status.get(
            request.service,
            health_pb2.HealthCheckResponse.UNKNOWN
        )
        yield health_pb2.HealthCheckResponse(status=status)

def serve():
    """Start the gRPC server"""
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10),
        options=[
            ('grpc.keepalive_time_ms', 30000),
            ('grpc.keepalive_timeout_ms', 5000),
            ('grpc.keepalive_permit_without_calls', True),
            ('grpc.http2.max_pings_without_data', 0),
            ('grpc.http2.min_time_between_pings_ms', 10000),
            ('grpc.http2.min_ping_interval_without_data_ms', 300000)
        ]
    )
    
    # Add services
    user_service = UserService()
    user_pb2_grpc.add_UserServiceServicer_to_server(user_service, server)
    
    health_checker = HealthChecker()
    health_pb2_grpc.add_HealthServicer_to_server(health_checker, server)
    
    # Enable reflection for debugging
    SERVICE_NAMES = (
        user_pb2.DESCRIPTOR.services_by_name['UserService'].full_name,
        health_pb2.DESCRIPTOR.services_by_name['Health'].full_name,
        reflection.SERVICE_NAME,
    )
    reflection.enable_server_reflection(SERVICE_NAMES, server)
    
    # Start server
    listen_addr = '[::]:9090'
    server.add_insecure_port(listen_addr)
    server.start()
    
    # Start Prometheus metrics server
    prometheus_client.start_http_server(8080)
    
    logger.info(f"gRPC User Service started on {listen_addr}")
    logger.info("Prometheus metrics available on :8080/metrics")
    logger.info("Health checks available via gRPC Health protocol")
    
    try:
        while True:
            time.sleep(86400)  # Keep server running
    except KeyboardInterrupt:
        logger.info("Shutting down gRPC server...")
        server.stop(0)

if __name__ == '__main__':
    serve()
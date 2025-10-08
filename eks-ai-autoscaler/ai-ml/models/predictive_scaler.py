#!/usr/bin/env python3
"""
AI/ML Predictive Scaling Engine for gRPC Autoscaler

This module implements machine learning models for predictive scaling
based on traffic patterns, historical data, and external factors.
"""

import asyncio
import json
import logging
import numpy as np
import pandas as pd
import pickle
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error
import boto3
import prometheus_client
from kubernetes import client, config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class TrafficPattern:
    """Represents a traffic pattern for analysis"""
    timestamp: datetime
    service_name: str
    namespace: str
    requests_per_second: float
    active_connections: int
    latency_p50: float
    latency_p99: float
    error_rate: float
    current_replicas: int
    cpu_usage: float
    memory_usage: float
    day_of_week: int
    hour_of_day: int
    is_weekend: bool
    
class PredictiveScalingEngine:
    """
    AI/ML engine for predictive scaling of gRPC microservices
    """
    
    def __init__(self, 
                 prometheus_url: str = "http://prometheus:9090",
                 model_storage_path: str = "/models",
                 aws_region: str = "us-west-2"):
        self.prometheus_url = prometheus_url
        self.model_storage_path = model_storage_path
        self.aws_region = aws_region
        
        # Models for different aspects of scaling
        self.demand_model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.latency_model = GradientBoostingRegressor(n_estimators=100, random_state=42)
        self.error_model = RandomForestRegressor(n_estimators=50, random_state=42)
        
        # Feature scalers
        self.demand_scaler = StandardScaler()
        self.latency_scaler = StandardScaler()
        self.error_scaler = StandardScaler()
        
        # Training data storage
        self.training_data = []
        self.model_metrics = {}
        
        # AWS clients
        self.cloudwatch = boto3.client('cloudwatch', region_name=aws_region)
        
        # Kubernetes client
        try:
            config.load_incluster_config()
        except:
            config.load_kube_config()
        self.k8s_client = client.ApiClient()
    
    async def collect_training_data(self, 
                                  service_name: str, 
                                  namespace: str,
                                  lookback_hours: int = 168) -> pd.DataFrame:
        """
        Collect historical training data from Prometheus and other sources
        """
        logger.info(f"Collecting training data for {namespace}/{service_name}")
        
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=lookback_hours)
        
        # Collect metrics from multiple sources
        prometheus_data = await self._collect_prometheus_data(
            service_name, namespace, start_time, end_time)
        
        cloudwatch_data = await self._collect_cloudwatch_data(
            service_name, namespace, start_time, end_time)
        
        kubernetes_data = await self._collect_kubernetes_data(
            service_name, namespace, start_time, end_time)
        
        # Merge data sources
        training_data = self._merge_data_sources(
            prometheus_data, cloudwatch_data, kubernetes_data)
        
        # Feature engineering
        training_data = self._engineer_features(training_data)
        
        return training_data
    
    async def _collect_prometheus_data(self, 
                                     service_name: str, 
                                     namespace: str,
                                     start_time: datetime, 
                                     end_time: datetime) -> pd.DataFrame:
        """Collect gRPC metrics from Prometheus"""
        
        queries = {
            'requests_per_second': f'rate(grpc_server_handled_total{{service="{service_name}",namespace="{namespace}"}}[5m])',
            'active_connections': f'grpc_server_connections_active{{service="{service_name}",namespace="{namespace}"}}',
            'latency_p50': f'histogram_quantile(0.5, rate(grpc_server_handling_seconds_bucket{{service="{service_name}",namespace="{namespace}"}}[5m]))',
            'latency_p99': f'histogram_quantile(0.99, rate(grpc_server_handling_seconds_bucket{{service="{service_name}",namespace="{namespace}"}}[5m]))',
            'error_rate': f'rate(grpc_server_handled_total{{service="{service_name}",namespace="{namespace}",grpc_code!="OK"}}[5m]) / rate(grpc_server_handled_total{{service="{service_name}",namespace="{namespace}"}}[5m]) * 100',
        }
        
        data = []
        
        # In a real implementation, you would use the Prometheus Python client
        # For now, we'll simulate the data structure
        current_time = start_time
        while current_time <= end_time:
            # Simulate realistic gRPC traffic patterns
            hour = current_time.hour
            day_of_week = current_time.weekday()
            
            # Simulate daily and weekly patterns
            base_rps = 50 + 40 * np.sin(2 * np.pi * hour / 24)  # Daily cycle
            if day_of_week >= 5:  # Weekend
                base_rps *= 0.6
            
            # Add some noise
            noise = np.random.normal(0, base_rps * 0.1)
            rps = max(0, base_rps + noise)
            
            data.append({
                'timestamp': current_time,
                'requests_per_second': rps,
                'active_connections': int(rps * 10),  # Assume 10 connections per RPS
                'latency_p50': 50 + np.random.normal(0, 10),
                'latency_p99': 200 + np.random.normal(0, 50),
                'error_rate': max(0, np.random.normal(1, 0.5)),
            })
            
            current_time += timedelta(minutes=5)
        
        return pd.DataFrame(data)
    
    async def _collect_cloudwatch_data(self, 
                                     service_name: str, 
                                     namespace: str,
                                     start_time: datetime, 
                                     end_time: datetime) -> pd.DataFrame:
        """Collect AWS CloudWatch metrics"""
        
        try:
            # Get EKS cluster metrics
            response = self.cloudwatch.get_metric_statistics(
                Namespace='AWS/EKS',
                MetricName='cluster_node_count',
                Dimensions=[
                    {'Name': 'ClusterName', 'Value': 'your-eks-cluster'}
                ],
                StartTime=start_time,
                EndTime=end_time,
                Period=300,  # 5 minutes
                Statistics=['Average']
            )
            
            data = []
            for point in response['Datapoints']:
                data.append({
                    'timestamp': point['Timestamp'],
                    'cluster_node_count': point['Average']
                })
            
            return pd.DataFrame(data)
            
        except Exception as e:
            logger.warning(f"Failed to collect CloudWatch data: {e}")
            return pd.DataFrame()
    
    async def _collect_kubernetes_data(self, 
                                     service_name: str, 
                                     namespace: str,
                                     start_time: datetime, 
                                     end_time: datetime) -> pd.DataFrame:
        """Collect Kubernetes resource usage data"""
        
        # In a real implementation, you would query the Kubernetes Metrics API
        # For now, we'll simulate resource usage patterns
        data = []
        current_time = start_time
        
        while current_time <= end_time:
            # Simulate CPU and memory usage patterns
            data.append({
                'timestamp': current_time,
                'cpu_usage': 30 + 20 * np.random.random(),  # 30-50% CPU
                'memory_usage': 40 + 30 * np.random.random(),  # 40-70% Memory
                'current_replicas': np.random.randint(2, 10),
            })
            current_time += timedelta(minutes=5)
        
        return pd.DataFrame(data)
    
    def _merge_data_sources(self, *dataframes) -> pd.DataFrame:
        """Merge data from different sources on timestamp"""
        
        if not dataframes or all(df.empty for df in dataframes):
            return pd.DataFrame()
        
        # Start with the first non-empty dataframe
        merged = None
        for df in dataframes:
            if not df.empty:
                if merged is None:
                    merged = df.copy()
                else:
                    merged = pd.merge(merged, df, on='timestamp', how='outer')
        
        # Fill missing values
        merged = merged.fillna(method='ffill').fillna(method='bfill')
        merged = merged.sort_values('timestamp').reset_index(drop=True)
        
        return merged
    
    def _engineer_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Engineer features for machine learning models"""
        
        if data.empty:
            return data
        
        data = data.copy()
        
        # Time-based features
        data['hour_of_day'] = pd.to_datetime(data['timestamp']).dt.hour
        data['day_of_week'] = pd.to_datetime(data['timestamp']).dt.dayofweek
        data['is_weekend'] = data['day_of_week'] >= 5
        data['month'] = pd.to_datetime(data['timestamp']).dt.month
        
        # Rolling statistics (trends)
        for column in ['requests_per_second', 'active_connections', 'latency_p50']:
            if column in data.columns:
                data[f'{column}_trend_1h'] = data[column].rolling(12, min_periods=1).mean()  # 1 hour trend
                data[f'{column}_trend_6h'] = data[column].rolling(72, min_periods=1).mean()  # 6 hour trend
                data[f'{column}_std_1h'] = data[column].rolling(12, min_periods=1).std().fillna(0)
        
        # Ratio features
        if 'requests_per_second' in data.columns and 'current_replicas' in data.columns:
            data['rps_per_replica'] = data['requests_per_second'] / data['current_replicas'].replace(0, 1)
        
        if 'active_connections' in data.columns and 'requests_per_second' in data.columns:
            data['connections_per_rps'] = data['active_connections'] / data['requests_per_second'].replace(0, 1)
        
        # Lag features (previous values)
        for column in ['requests_per_second', 'active_connections']:
            if column in data.columns:
                data[f'{column}_lag_1'] = data[column].shift(1)
                data[f'{column}_lag_12'] = data[column].shift(12)  # 1 hour ago
        
        # Fill NaN values created by feature engineering
        data = data.fillna(0)
        
        return data
    
    async def train_models(self, 
                          service_name: str, 
                          namespace: str,
                          lookback_hours: int = 168) -> Dict[str, float]:
        """
        Train ML models for predictive scaling
        """
        logger.info(f"Training models for {namespace}/{service_name}")
        
        # Collect training data
        training_data = await self.collect_training_data(
            service_name, namespace, lookback_hours)
        
        if training_data.empty:
            raise ValueError("No training data available")
        
        # Prepare features and targets
        feature_columns = [
            'hour_of_day', 'day_of_week', 'is_weekend', 'month',
            'requests_per_second_trend_1h', 'requests_per_second_trend_6h',
            'active_connections_trend_1h', 'active_connections_trend_6h',
            'latency_p50_trend_1h', 'cpu_usage', 'memory_usage',
            'requests_per_second_lag_1', 'requests_per_second_lag_12',
            'rps_per_replica', 'connections_per_rps'
        ]
        
        # Filter available features
        available_features = [col for col in feature_columns if col in training_data.columns]
        X = training_data[available_features]
        
        # Targets for different models
        y_demand = training_data['requests_per_second'].shift(-12)  # Predict 1 hour ahead
        y_latency = training_data['latency_p50'].shift(-12)
        y_error = training_data['error_rate'].shift(-12)
        
        # Remove NaN values
        mask = ~(y_demand.isna() | y_latency.isna() | y_error.isna())
        X = X[mask]
        y_demand = y_demand[mask]
        y_latency = y_latency[mask]
        y_error = y_error[mask]
        
        if len(X) < 20:  # Minimum data requirement
            raise ValueError("Insufficient training data")
        
        # Split data (80% train, 20% test)
        split_idx = int(len(X) * 0.8)
        X_train, X_test = X[:split_idx], X[split_idx:]
        y_demand_train, y_demand_test = y_demand[:split_idx], y_demand[split_idx:]
        y_latency_train, y_latency_test = y_latency[:split_idx], y_latency[split_idx:]
        y_error_train, y_error_test = y_error[:split_idx], y_error[split_idx:]
        
        # Scale features
        X_train_scaled = self.demand_scaler.fit_transform(X_train)
        X_test_scaled = self.demand_scaler.transform(X_test)
        
        # Train models
        self.demand_model.fit(X_train_scaled, y_demand_train)
        self.latency_model.fit(X_train_scaled, y_latency_train)
        self.error_model.fit(X_train_scaled, y_error_train)
        
        # Calculate metrics
        demand_pred = self.demand_model.predict(X_test_scaled)
        latency_pred = self.latency_model.predict(X_test_scaled)
        error_pred = self.error_model.predict(X_test_scaled)
        
        metrics = {
            'demand_mae': mean_absolute_error(y_demand_test, demand_pred),
            'demand_rmse': np.sqrt(mean_squared_error(y_demand_test, demand_pred)),
            'latency_mae': mean_absolute_error(y_latency_test, latency_pred),
            'latency_rmse': np.sqrt(mean_squared_error(y_latency_test, latency_pred)),
            'error_mae': mean_absolute_error(y_error_test, error_pred),
            'error_rmse': np.sqrt(mean_squared_error(y_error_test, error_pred)),
            'training_samples': len(X_train),
            'test_samples': len(X_test),
            'features_used': len(available_features)
        }
        
        self.model_metrics[f"{namespace}/{service_name}"] = metrics
        
        # Save models
        await self.save_models(service_name, namespace)
        
        logger.info(f"Model training completed. Demand MAE: {metrics['demand_mae']:.2f}")
        
        return metrics
    
    async def predict_scaling_need(self, 
                                 service_name: str, 
                                 namespace: str,
                                 current_metrics: Dict[str, Any],
                                 prediction_window_minutes: int = 60) -> Dict[str, Any]:
        """
        Predict scaling requirements based on current state and ML models
        """
        try:
            # Load models if not in memory
            if not hasattr(self.demand_model, 'feature_importances_'):
                await self.load_models(service_name, namespace)
            
            # Prepare current features
            current_time = datetime.now()
            features = {
                'hour_of_day': current_time.hour,
                'day_of_week': current_time.weekday(),
                'is_weekend': current_time.weekday() >= 5,
                'month': current_time.month,
                **current_metrics
            }
            
            # Create feature vector
            feature_columns = [
                'hour_of_day', 'day_of_week', 'is_weekend', 'month',
                'requests_per_second_trend_1h', 'requests_per_second_trend_6h',
                'active_connections_trend_1h', 'active_connections_trend_6h',
                'latency_p50_trend_1h', 'cpu_usage', 'memory_usage',
                'requests_per_second_lag_1', 'requests_per_second_lag_12',
                'rps_per_replica', 'connections_per_rps'
            ]
            
            X = np.array([[features.get(col, 0) for col in feature_columns]])
            X_scaled = self.demand_scaler.transform(X)
            
            # Make predictions
            predicted_demand = self.demand_model.predict(X_scaled)[0]
            predicted_latency = self.latency_model.predict(X_scaled)[0]
            predicted_error = self.error_model.predict(X_scaled)[0]
            
            # Calculate confidence intervals
            demand_std = np.std([tree.predict(X_scaled)[0] for tree in self.demand_model.estimators_])
            
            # Calculate recommended replicas
            current_replicas = current_metrics.get('current_replicas', 3)
            current_rps = current_metrics.get('requests_per_second', 0)
            
            if current_rps > 0:
                rps_per_replica = current_rps / current_replicas
                recommended_replicas = max(1, int(predicted_demand / rps_per_replica))
            else:
                recommended_replicas = current_replicas
            
            # Apply safety margins
            if predicted_latency > 200:  # High latency predicted
                recommended_replicas = int(recommended_replicas * 1.2)
            if predicted_error > 5:  # High error rate predicted
                recommended_replicas = int(recommended_replicas * 1.3)
            
            # Confidence scoring
            confidence = min(1.0, 1.0 / (1.0 + demand_std / max(predicted_demand, 1)))
            
            prediction = {
                'predicted_demand': float(predicted_demand),
                'predicted_latency': float(predicted_latency),
                'predicted_error_rate': float(predicted_error),
                'recommended_replicas': recommended_replicas,
                'current_replicas': current_replicas,
                'confidence': float(confidence),
                'prediction_window_minutes': prediction_window_minutes,
                'timestamp': current_time.isoformat(),
                'reasoning': self._generate_scaling_reasoning(
                    predicted_demand, predicted_latency, predicted_error, 
                    current_metrics, recommended_replicas)
            }
            
            return prediction
            
        except Exception as e:
            logger.error(f"Prediction failed: {e}")
            return {
                'error': str(e),
                'recommended_replicas': current_metrics.get('current_replicas', 3),
                'confidence': 0.0,
                'timestamp': datetime.now().isoformat()
            }
    
    def _generate_scaling_reasoning(self, 
                                  predicted_demand: float,
                                  predicted_latency: float, 
                                  predicted_error: float,
                                  current_metrics: Dict[str, Any],
                                  recommended_replicas: int) -> str:
        """Generate human-readable reasoning for scaling decision"""
        
        reasons = []
        current_rps = current_metrics.get('requests_per_second', 0)
        current_replicas = current_metrics.get('current_replicas', 3)
        
        if predicted_demand > current_rps * 1.2:
            reasons.append(f"Traffic spike predicted: {predicted_demand:.1f} RPS (current: {current_rps:.1f})")
        elif predicted_demand < current_rps * 0.8:
            reasons.append(f"Traffic decrease predicted: {predicted_demand:.1f} RPS (current: {current_rps:.1f})")
        
        if predicted_latency > 200:
            reasons.append(f"High latency predicted: {predicted_latency:.1f}ms")
        
        if predicted_error > 2:
            reasons.append(f"Increased error rate predicted: {predicted_error:.1f}%")
        
        if recommended_replicas > current_replicas:
            reasons.append("Scaling up to handle increased load")
        elif recommended_replicas < current_replicas:
            reasons.append("Scaling down to optimize resources")
        else:
            reasons.append("No scaling needed - current capacity adequate")
        
        return "; ".join(reasons) if reasons else "Maintaining current scale"
    
    async def save_models(self, service_name: str, namespace: str):
        """Save trained models to storage"""
        
        model_data = {
            'demand_model': self.demand_model,
            'latency_model': self.latency_model,
            'error_model': self.error_model,
            'demand_scaler': self.demand_scaler,
            'latency_scaler': self.latency_scaler,
            'error_scaler': self.error_scaler,
            'metrics': self.model_metrics.get(f"{namespace}/{service_name}", {}),
            'timestamp': datetime.now().isoformat()
        }
        
        filename = f"{self.model_storage_path}/{namespace}_{service_name}_models.pkl"
        
        with open(filename, 'wb') as f:
            pickle.dump(model_data, f)
        
        logger.info(f"Models saved to {filename}")
    
    async def load_models(self, service_name: str, namespace: str):
        """Load trained models from storage"""
        
        filename = f"{self.model_storage_path}/{namespace}_{service_name}_models.pkl"
        
        try:
            with open(filename, 'rb') as f:
                model_data = pickle.load(f)
            
            self.demand_model = model_data['demand_model']
            self.latency_model = model_data['latency_model']
            self.error_model = model_data['error_model']
            self.demand_scaler = model_data['demand_scaler']
            self.latency_scaler = model_data['latency_scaler']
            self.error_scaler = model_data['error_scaler']
            
            logger.info(f"Models loaded from {filename}")
            
        except FileNotFoundError:
            logger.warning(f"No saved models found for {namespace}/{service_name}")
            raise ValueError("Models not found - please train first")
    
    async def get_feature_importance(self, 
                                   service_name: str, 
                                   namespace: str) -> Dict[str, float]:
        """Get feature importance from trained models"""
        
        try:
            if not hasattr(self.demand_model, 'feature_importances_'):
                await self.load_models(service_name, namespace)
            
            feature_columns = [
                'hour_of_day', 'day_of_week', 'is_weekend', 'month',
                'requests_per_second_trend_1h', 'requests_per_second_trend_6h',
                'active_connections_trend_1h', 'active_connections_trend_6h',
                'latency_p50_trend_1h', 'cpu_usage', 'memory_usage',
                'requests_per_second_lag_1', 'requests_per_second_lag_12',
                'rps_per_replica', 'connections_per_rps'
            ]
            
            importance_dict = {}
            for i, importance in enumerate(self.demand_model.feature_importances_):
                if i < len(feature_columns):
                    importance_dict[feature_columns[i]] = float(importance)
            
            # Sort by importance
            return dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))
            
        except Exception as e:
            logger.error(f"Failed to get feature importance: {e}")
            return {}

# Example usage and testing functions
if __name__ == "__main__":
    async def main():
        # Initialize the predictive scaling engine
        engine = PredictiveScalingEngine()
        
        # Example: Train models
        try:
            metrics = await engine.train_models("user-service", "default", lookback_hours=24)
            print(f"Training metrics: {metrics}")
            
            # Example: Make prediction
            current_metrics = {
                'requests_per_second': 75.5,
                'active_connections': 850,
                'latency_p50': 45.2,
                'cpu_usage': 65.0,
                'memory_usage': 58.3,
                'current_replicas': 5,
                'requests_per_second_trend_1h': 70.2,
                'requests_per_second_trend_6h': 65.8,
                'active_connections_trend_1h': 800,
                'active_connections_trend_6h': 750,
                'latency_p50_trend_1h': 42.1,
                'requests_per_second_lag_1': 73.1,
                'requests_per_second_lag_12': 68.9,
                'rps_per_replica': 15.1,
                'connections_per_rps': 11.3
            }
            
            prediction = await engine.predict_scaling_need(
                "user-service", "default", current_metrics, 60)
            print(f"Scaling prediction: {prediction}")
            
            # Get feature importance
            importance = await engine.get_feature_importance("user-service", "default")
            print(f"Feature importance: {importance}")
            
        except Exception as e:
            print(f"Error: {e}")
    
    # Run the example
    asyncio.run(main())
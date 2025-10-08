package metrics

import (
	"context"
	"fmt"
	"sync"
	"time"

	"github.com/prometheus/client_golang/api"
	v1 "github.com/prometheus/client_golang/api/prometheus/v1"
	"github.com/prometheus/common/model"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
	"k8s.io/apimachinery/pkg/labels"
	"k8s.io/client-go/kubernetes"
	"sigs.k8s.io/controller-runtime/pkg/log"
)

// GRPCMetrics represents collected gRPC metrics for a service
type GRPCMetrics struct {
	Service             string            `json:"service"`
	Namespace           string            `json:"namespace"`
	RequestsPerSecond   float64           `json:"requestsPerSecond"`
	ActiveConnections   int64             `json:"activeConnections"`
	AverageLatencyMs    float64           `json:"averageLatencyMs"`
	P99LatencyMs        float64           `json:"p99LatencyMs"`
	ErrorRate           float64           `json:"errorRate"`
	MethodCalls         map[string]int64  `json:"methodCalls"`
	ConnectionDuration  time.Duration     `json:"connectionDuration"`
	BytesReceived       int64             `json:"bytesReceived"`
	BytesSent           int64             `json:"bytesSent"`
	LastUpdated         time.Time         `json:"lastUpdated"`
}

// ScalingMetrics represents processed metrics for scaling decisions
type ScalingMetrics struct {
	Service             string    `json:"service"`
	Namespace           string    `json:"namespace"`
	CurrentReplicas     int32     `json:"currentReplicas"`
	RecommendedReplicas int32     `json:"recommendedReplicas"`
	ScalingReason       string    `json:"scalingReason"`
	Confidence          float64   `json:"confidence"`
	LastEvaluated       time.Time `json:"lastEvaluated"`
}

// MetricsCollector collects gRPC metrics from various sources
type MetricsCollector struct {
	prometheusClient  v1.API
	kubernetesClient  kubernetes.Interface
	metricsCache      map[string]*GRPCMetrics
	cacheMutex        sync.RWMutex
	scraperInterval   time.Duration
	retentionPeriod   time.Duration
}

// MetricsCollectorConfig configuration for metrics collection
type MetricsCollectorConfig struct {
	PrometheusURL     string        `json:"prometheusUrl"`
	ScraperInterval   time.Duration `json:"scraperInterval"`
	RetentionPeriod   time.Duration `json:"retentionPeriod"`
	EnableServiceMesh bool          `json:"enableServiceMesh"`
	ServiceMeshType   string        `json:"serviceMeshType"` // istio, linkerd, consul
}

// NewMetricsCollector creates a new metrics collector instance
func NewMetricsCollector(config MetricsCollectorConfig, kubeClient kubernetes.Interface) (*MetricsCollector, error) {
	client, err := api.NewClient(api.Config{
		Address: config.PrometheusURL,
	})
	if err != nil {
		return nil, fmt.Errorf("error creating prometheus client: %w", err)
	}

	return &MetricsCollector{
		prometheusClient:  v1.NewAPI(client),
		kubernetesClient:  kubeClient,
		metricsCache:      make(map[string]*GRPCMetrics),
		scraperInterval:   config.ScraperInterval,
		retentionPeriod:   config.RetentionPeriod,
	}, nil
}

// Start begins metrics collection
func (mc *MetricsCollector) Start(ctx context.Context) error {
	logger := log.FromContext(ctx)
	logger.Info("Starting gRPC metrics collector")

	ticker := time.NewTicker(mc.scraperInterval)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			logger.Info("Stopping metrics collector")
			return ctx.Err()
		case <-ticker.C:
			if err := mc.collectMetrics(ctx); err != nil {
				logger.Error(err, "Error collecting metrics")
			}
		}
	}
}

// GetMetrics returns current metrics for a service
func (mc *MetricsCollector) GetMetrics(service, namespace string) (*GRPCMetrics, bool) {
	mc.cacheMutex.RLock()
	defer mc.cacheMutex.RUnlock()
	
	key := fmt.Sprintf("%s/%s", namespace, service)
	metrics, exists := mc.metricsCache[key]
	return metrics, exists
}

// collectMetrics collects metrics from Prometheus and updates cache
func (mc *MetricsCollector) collectMetrics(ctx context.Context) error {
	logger := log.FromContext(ctx)
	
	// Get list of services with gRPC autoscaling enabled
	services, err := mc.getMonitoredServices(ctx)
	if err != nil {
		return fmt.Errorf("error getting monitored services: %w", err)
	}

	var wg sync.WaitGroup
	for _, service := range services {
		wg.Add(1)
		go func(svc ServiceInfo) {
			defer wg.Done()
			if err := mc.collectServiceMetrics(ctx, svc); err != nil {
				logger.Error(err, "Error collecting service metrics", "service", svc.Name, "namespace", svc.Namespace)
			}
		}(service)
	}
	
	wg.Wait()
	return nil
}

type ServiceInfo struct {
	Name      string
	Namespace string
	Labels    map[string]string
}

// getMonitoredServices gets services that have gRPC autoscaling enabled
func (mc *MetricsCollector) getMonitoredServices(ctx context.Context) ([]ServiceInfo, error) {
	// Query services with gRPC autoscaler annotations
	labelSelector := labels.Set{
		"grpc.autoscaler.io/metrics": "true",
	}.AsSelector()

	services, err := mc.kubernetesClient.CoreV1().Services("").List(ctx, metav1.ListOptions{
		LabelSelector: labelSelector.String(),
	})
	if err != nil {
		return nil, err
	}

	var result []ServiceInfo
	for _, svc := range services.Items {
		result = append(result, ServiceInfo{
			Name:      svc.Name,
			Namespace: svc.Namespace,
			Labels:    svc.Labels,
		})
	}
	
	return result, nil
}

// collectServiceMetrics collects metrics for a specific service
func (mc *MetricsCollector) collectServiceMetrics(ctx context.Context, service ServiceInfo) error {
	metrics := &GRPCMetrics{
		Service:      service.Name,
		Namespace:    service.Namespace,
		MethodCalls:  make(map[string]int64),
		LastUpdated:  time.Now(),
	}

	// Collect various gRPC metrics
	if err := mc.collectRequestMetrics(ctx, service, metrics); err != nil {
		return err
	}
	
	if err := mc.collectConnectionMetrics(ctx, service, metrics); err != nil {
		return err
	}
	
	if err := mc.collectLatencyMetrics(ctx, service, metrics); err != nil {
		return err
	}
	
	if err := mc.collectErrorMetrics(ctx, service, metrics); err != nil {
		return err
	}
	
	if err := mc.collectMethodMetrics(ctx, service, metrics); err != nil {
		return err
	}

	// Update cache
	mc.cacheMutex.Lock()
	key := fmt.Sprintf("%s/%s", service.Namespace, service.Name)
	mc.metricsCache[key] = metrics
	mc.cacheMutex.Unlock()

	return nil
}

// collectRequestMetrics collects request rate metrics
func (mc *MetricsCollector) collectRequestMetrics(ctx context.Context, service ServiceInfo, metrics *GRPCMetrics) error {
	// Query for gRPC request rate
	query := fmt.Sprintf(`rate(grpc_server_handled_total{service="%s",namespace="%s"}[1m])`, 
		service.Name, service.Namespace)
	
	value, err := mc.queryPrometheus(ctx, query)
	if err != nil {
		return err
	}
	
	metrics.RequestsPerSecond = value
	return nil
}

// collectConnectionMetrics collects active connection metrics
func (mc *MetricsCollector) collectConnectionMetrics(ctx context.Context, service ServiceInfo, metrics *GRPCMetrics) error {
	// Query for active gRPC connections
	query := fmt.Sprintf(`grpc_server_connections_active{service="%s",namespace="%s"}`, 
		service.Name, service.Namespace)
	
	value, err := mc.queryPrometheus(ctx, query)
	if err != nil {
		return err
	}
	
	metrics.ActiveConnections = int64(value)
	return nil
}

// collectLatencyMetrics collects latency metrics
func (mc *MetricsCollector) collectLatencyMetrics(ctx context.Context, service ServiceInfo, metrics *GRPCMetrics) error {
	// Average latency
	avgQuery := fmt.Sprintf(`rate(grpc_server_handling_seconds_sum{service="%s",namespace="%s"}[1m]) / rate(grpc_server_handling_seconds_count{service="%s",namespace="%s"}[1m]) * 1000`, 
		service.Name, service.Namespace, service.Name, service.Namespace)
	
	avgLatency, err := mc.queryPrometheus(ctx, avgQuery)
	if err != nil {
		return err
	}
	metrics.AverageLatencyMs = avgLatency

	// P99 latency
	p99Query := fmt.Sprintf(`histogram_quantile(0.99, rate(grpc_server_handling_seconds_bucket{service="%s",namespace="%s"}[1m])) * 1000`, 
		service.Name, service.Namespace)
	
	p99Latency, err := mc.queryPrometheus(ctx, p99Query)
	if err != nil {
		return err
	}
	metrics.P99LatencyMs = p99Latency

	return nil
}

// collectErrorMetrics collects error rate metrics
func (mc *MetricsCollector) collectErrorMetrics(ctx context.Context, service ServiceInfo, metrics *GRPCMetrics) error {
	// Error rate calculation
	query := fmt.Sprintf(`rate(grpc_server_handled_total{service="%s",namespace="%s",grpc_code!="OK"}[1m]) / rate(grpc_server_handled_total{service="%s",namespace="%s"}[1m]) * 100`, 
		service.Name, service.Namespace, service.Name, service.Namespace)
	
	errorRate, err := mc.queryPrometheus(ctx, query)
	if err != nil {
		return err
	}
	
	metrics.ErrorRate = errorRate
	return nil
}

// collectMethodMetrics collects per-method call statistics
func (mc *MetricsCollector) collectMethodMetrics(ctx context.Context, service ServiceInfo, metrics *GRPCMetrics) error {
	// Query for method-specific metrics
	query := fmt.Sprintf(`rate(grpc_server_handled_total{service="%s",namespace="%s"}[1m])`, 
		service.Name, service.Namespace)
	
	result, warnings, err := mc.prometheusClient.Query(ctx, query, time.Now())
	if err != nil {
		return err
	}
	
	if len(warnings) > 0 {
		log.FromContext(ctx).Info("Prometheus query warnings", "warnings", warnings)
	}

	// Process vector results to extract per-method metrics
	if vector, ok := result.(model.Vector); ok {
		for _, sample := range vector {
			if method, exists := sample.Metric["grpc_method"]; exists {
				metrics.MethodCalls[string(method)] = int64(sample.Value)
			}
		}
	}

	return nil
}

// queryPrometheus executes a Prometheus query and returns a single value
func (mc *MetricsCollector) queryPrometheus(ctx context.Context, query string) (float64, error) {
	result, warnings, err := mc.prometheusClient.Query(ctx, query, time.Now())
	if err != nil {
		return 0, err
	}
	
	if len(warnings) > 0 {
		log.FromContext(ctx).Info("Prometheus query warnings", "warnings", warnings)
	}

	// Handle different result types
	switch {
	case result.Type() == model.ValVector:
		vector := result.(model.Vector)
		if len(vector) > 0 {
			return float64(vector[0].Value), nil
		}
	case result.Type() == model.ValScalar:
		scalar := result.(*model.Scalar)
		return float64(scalar.Value), nil
	}

	return 0, nil
}

// GetScalingRecommendation analyzes metrics and provides scaling recommendation
func (mc *MetricsCollector) GetScalingRecommendation(service, namespace string, triggers []ScalingTrigger, currentReplicas int32) (*ScalingMetrics, error) {
	metrics, exists := mc.GetMetrics(service, namespace)
	if !exists {
		return nil, fmt.Errorf("no metrics available for service %s/%s", namespace, service)
	}

	recommendation := &ScalingMetrics{
		Service:         service,
		Namespace:       namespace,
		CurrentReplicas: currentReplicas,
		LastEvaluated:   time.Now(),
	}

	// Analyze each trigger
	scaleUpVotes := 0
	scaleDownVotes := 0
	maxRecommendedReplicas := currentReplicas
	
	for _, trigger := range triggers {
		replicas, reason, confidence := mc.evaluateTrigger(trigger, metrics, currentReplicas)
		
		if replicas > currentReplicas {
			scaleUpVotes++
			if replicas > maxRecommendedReplicas {
				maxRecommendedReplicas = replicas
				recommendation.ScalingReason = reason
				recommendation.Confidence = confidence
			}
		} else if replicas < currentReplicas {
			scaleDownVotes++
		}
	}

	// Make final scaling decision
	if scaleUpVotes > 0 {
		recommendation.RecommendedReplicas = maxRecommendedReplicas
	} else if scaleDownVotes > len(triggers)/2 { // Only scale down if majority agrees
		recommendation.RecommendedReplicas = currentReplicas - 1
		recommendation.ScalingReason = "Multiple triggers suggest scale down"
		recommendation.Confidence = 0.7
	} else {
		recommendation.RecommendedReplicas = currentReplicas
		recommendation.ScalingReason = "No scaling needed"
		recommendation.Confidence = 0.8
	}

	return recommendation, nil
}

type ScalingTrigger struct {
	Type      string  `json:"type"`
	Threshold float64 `json:"threshold"`
	Window    string  `json:"window"`
}

// evaluateTrigger evaluates a single scaling trigger
func (mc *MetricsCollector) evaluateTrigger(trigger ScalingTrigger, metrics *GRPCMetrics, currentReplicas int32) (int32, string, float64) {
	switch trigger.Type {
	case "grpc-requests":
		if metrics.RequestsPerSecond > trigger.Threshold {
			// Simple linear scaling based on request rate
			scaleFactor := metrics.RequestsPerSecond / trigger.Threshold
			newReplicas := int32(float64(currentReplicas) * scaleFactor)
			return newReplicas, fmt.Sprintf("Request rate %.2f > threshold %.2f", metrics.RequestsPerSecond, trigger.Threshold), 0.9
		}
		
	case "grpc-connections":
		if float64(metrics.ActiveConnections) > trigger.Threshold {
			scaleFactor := float64(metrics.ActiveConnections) / trigger.Threshold
			newReplicas := int32(float64(currentReplicas) * scaleFactor)
			return newReplicas, fmt.Sprintf("Active connections %d > threshold %.0f", metrics.ActiveConnections, trigger.Threshold), 0.8
		}
		
	case "grpc-latency":
		if metrics.AverageLatencyMs > trigger.Threshold {
			// More aggressive scaling for latency issues
			scaleFactor := metrics.AverageLatencyMs / trigger.Threshold
			newReplicas := int32(float64(currentReplicas) * scaleFactor * 1.5) // 50% more aggressive
			return newReplicas, fmt.Sprintf("Average latency %.2fms > threshold %.2fms", metrics.AverageLatencyMs, trigger.Threshold), 0.95
		}
		
	case "grpc-errors":
		if metrics.ErrorRate > trigger.Threshold {
			// Very aggressive scaling for error rates
			newReplicas := currentReplicas * 2 // Double the replicas
			return newReplicas, fmt.Sprintf("Error rate %.2f%% > threshold %.2f%%", metrics.ErrorRate, trigger.Threshold), 0.85
		}
	}
	
	return currentReplicas, "No scaling needed", 0.7
}

// CleanupOldMetrics removes old metrics from cache
func (mc *MetricsCollector) CleanupOldMetrics() {
	mc.cacheMutex.Lock()
	defer mc.cacheMutex.Unlock()
	
	cutoff := time.Now().Add(-mc.retentionPeriod)
	for key, metrics := range mc.metricsCache {
		if metrics.LastUpdated.Before(cutoff) {
			delete(mc.metricsCache, key)
		}
	}
}
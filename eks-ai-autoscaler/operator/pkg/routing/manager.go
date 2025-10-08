package routing

import (
	"context"
	"fmt"
	"sync"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/health/grpc_health_v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/client-go/kubernetes"
	"sigs.k8s.io/controller-runtime/pkg/log"

	grpcv1 "github.com/grpc-autoscaler/operator/pkg/apis/grpc/v1"
)

// Manager handles traffic routing and connection draining for gRPC services
type Manager struct {
	kubeClient       kubernetes.Interface
	activeConnections map[string]*ConnectionPool
	drainingSessions  map[string]*DrainSession
	mutex            sync.RWMutex
}

// ConnectionPool tracks active gRPC connections for a service
type ConnectionPool struct {
	ServiceName   string                    `json:"serviceName"`
	Namespace     string                    `json:"namespace"`
	Connections   map[string]*Connection    `json:"connections"`
	LoadBalancer  LoadBalancer              `json:"loadBalancer"`
	HealthChecker *HealthChecker            `json:"healthChecker"`
	mutex         sync.RWMutex
}

// Connection represents an active gRPC connection
type Connection struct {
	ID            string            `json:"id"`
	PodIP         string            `json:"podIP"`
	Port          int32             `json:"port"`
	ActiveStreams int32             `json:"activeStreams"`
	LastActivity  time.Time         `json:"lastActivity"`
	Metadata      map[string]string `json:"metadata"`
	GRPCConn      *grpc.ClientConn  `json:"-"`
}

// DrainSession manages the connection draining process
type DrainSession struct {
	ServiceName     string        `json:"serviceName"`
	Namespace       string        `json:"namespace"`
	StartTime       time.Time     `json:"startTime"`
	Timeout         time.Duration `json:"timeout"`
	TargetPods      []string      `json:"targetPods"`
	DrainedCount    int           `json:"drainedCount"`
	RemainingCount  int           `json:"remainingCount"`
	Status          string        `json:"status"` // "in-progress", "completed", "timeout"
}

// LoadBalancer defines the load balancing strategy
type LoadBalancer struct {
	Strategy   string                  `json:"strategy"` // round-robin, least-connections, consistent-hash
	Weights    map[string]int          `json:"weights"`
	Endpoints  []*Endpoint             `json:"endpoints"`
	nextIndex  int
	mutex      sync.RWMutex
}

// Endpoint represents a service endpoint
type Endpoint struct {
	PodIP       string    `json:"podIP"`
	Port        int32     `json:"port"`
	Weight      int       `json:"weight"`
	Healthy     bool      `json:"healthy"`
	Connections int32     `json:"connections"`
	LastCheck   time.Time `json:"lastCheck"`
}

// HealthChecker monitors endpoint health
type HealthChecker struct {
	Interval    time.Duration         `json:"interval"`
	Timeout     time.Duration         `json:"timeout"`
	ServicePath string                `json:"servicePath"`
	Results     map[string]*HealthResult `json:"results"`
	stopCh      chan struct{}
}

type HealthResult struct {
	Healthy   bool      `json:"healthy"`
	LastCheck time.Time `json:"lastCheck"`
	Error     string    `json:"error,omitempty"`
}

// NewManager creates a new routing manager
func NewManager(kubeClient kubernetes.Interface) *Manager {
	return &Manager{
		kubeClient:        kubeClient,
		activeConnections: make(map[string]*ConnectionPool),
		drainingSessions:  make(map[string]*DrainSession),
	}
}

// InitializeRouting sets up routing for a gRPC service
func (m *Manager) InitializeRouting(ctx context.Context, grpcScaler *grpcv1.GRPCScaler) error {
	logger := log.FromContext(ctx)
	key := fmt.Sprintf("%s/%s", grpcScaler.Namespace, grpcScaler.Spec.Service)
	
	logger.Info("Initializing routing", "service", grpcScaler.Spec.Service)

	// Get service endpoints
	endpoints, err := m.getServiceEndpoints(ctx, grpcScaler)
	if err != nil {
		return fmt.Errorf("failed to get service endpoints: %w", err)
	}

	// Create connection pool
	pool := &ConnectionPool{
		ServiceName:  grpcScaler.Spec.Service,
		Namespace:    grpcScaler.Namespace,
		Connections:  make(map[string]*Connection),
		LoadBalancer: LoadBalancer{
			Strategy:  grpcScaler.Spec.Routing.LoadBalancing,
			Weights:   make(map[string]int),
			Endpoints: endpoints,
		},
		HealthChecker: &HealthChecker{
			Interval:    30 * time.Second,
			Timeout:     5 * time.Second,
			ServicePath: grpcScaler.Spec.Routing.HealthCheckPath,
			Results:     make(map[string]*HealthResult),
			stopCh:      make(chan struct{}),
		},
	}

	// Start health checking
	go pool.HealthChecker.Start(ctx, endpoints)

	// Store in manager
	m.mutex.Lock()
	m.activeConnections[key] = pool
	m.mutex.Unlock()

	return nil
}

// DrainConnections initiates connection draining for scale-down events
func (m *Manager) DrainConnections(ctx context.Context, grpcScaler *grpcv1.GRPCScaler, timeoutSeconds int32) error {
	logger := log.FromContext(ctx)
	key := fmt.Sprintf("%s/%s", grpcScaler.Namespace, grpcScaler.Spec.Service)

	logger.Info("Starting connection draining", 
		"service", grpcScaler.Spec.Service,
		"timeout", timeoutSeconds)

	// Get pods that will be scaled down
	targetPods, err := m.getScaleDownTargets(ctx, grpcScaler)
	if err != nil {
		return fmt.Errorf("failed to identify scale-down targets: %w", err)
	}

	// Create drain session
	session := &DrainSession{
		ServiceName:    grpcScaler.Spec.Service,
		Namespace:      grpcScaler.Namespace,
		StartTime:      time.Now(),
		Timeout:        time.Duration(timeoutSeconds) * time.Second,
		TargetPods:     targetPods,
		RemainingCount: len(targetPods),
		Status:         "in-progress",
	}

	// Store session
	m.mutex.Lock()
	m.drainingSessions[key] = session
	m.mutex.Unlock()

	// Start draining process
	go m.executeDraining(ctx, session)

	return nil
}

// executeDraining performs the actual connection draining
func (m *Manager) executeDraining(ctx context.Context, session *DrainSession) {
	logger := log.FromContext(ctx)
	ticker := time.NewTicker(5 * time.Second) // Check every 5 seconds
	defer ticker.Stop()
	
	timeout := time.After(session.Timeout)

	for {
		select {
		case <-timeout:
			logger.Info("Connection draining timeout reached", 
				"service", session.ServiceName,
				"remaining", session.RemainingCount)
			session.Status = "timeout"
			return

		case <-ticker.C:
			drained := m.checkDrainProgress(ctx, session)
			if drained {
				logger.Info("Connection draining completed", 
					"service", session.ServiceName,
					"duration", time.Since(session.StartTime))
				session.Status = "completed"
				return
			}

		case <-ctx.Done():
			session.Status = "cancelled"
			return
		}
	}
}

// checkDrainProgress checks if draining is complete
func (m *Manager) checkDrainProgress(ctx context.Context, session *DrainSession) bool {
	key := fmt.Sprintf("%s/%s", session.Namespace, session.ServiceName)
	
	m.mutex.RLock()
	pool, exists := m.activeConnections[key]
	m.mutex.RUnlock()
	
	if !exists {
		return true
	}

	pool.mutex.RLock()
	defer pool.mutex.RUnlock()

	remainingConnections := 0
	for _, conn := range pool.Connections {
		// Check if connection belongs to a pod being drained
		for _, podIP := range session.TargetPods {
			if conn.PodIP == podIP && conn.ActiveStreams > 0 {
				remainingConnections++
			}
		}
	}

	session.RemainingCount = remainingConnections
	return remainingConnections == 0
}

// getServiceEndpoints retrieves current service endpoints
func (m *Manager) getServiceEndpoints(ctx context.Context, grpcScaler *grpcv1.GRPCScaler) ([]*Endpoint, error) {
	endpoints, err := m.kubeClient.CoreV1().Endpoints(grpcScaler.Namespace).Get(
		ctx, grpcScaler.Spec.Service, metav1.GetOptions{})
	if err != nil {
		return nil, err
	}

	var result []*Endpoint
	for _, subset := range endpoints.Subsets {
		for _, addr := range subset.Addresses {
			for _, port := range subset.Ports {
				endpoint := &Endpoint{
					PodIP:   addr.IP,
					Port:    port.Port,
					Weight:  100, // Default weight
					Healthy: true,
				}
				result = append(result, endpoint)
			}
		}
	}

	return result, nil
}

// getScaleDownTargets identifies pods that will be scaled down
func (m *Manager) getScaleDownTargets(ctx context.Context, grpcScaler *grpcv1.GRPCScaler) ([]string, error) {
	// Get current pods
	deploymentName := grpcScaler.Spec.Service
	if grpcScaler.Spec.Scaling.TargetDeployment != "" {
		deploymentName = grpcScaler.Spec.Scaling.TargetDeployment
	}

	deployment, err := m.kubeClient.AppsV1().Deployments(grpcScaler.Namespace).Get(
		ctx, deploymentName, metav1.GetOptions{})
	if err != nil {
		return nil, err
	}

	pods, err := m.kubeClient.CoreV1().Pods(grpcScaler.Namespace).List(ctx, metav1.ListOptions{
		LabelSelector: metav1.FormatLabelSelector(deployment.Spec.Selector),
	})
	if err != nil {
		return nil, err
	}

	// Return pod IPs (in real implementation, would use more sophisticated logic)
	var podIPs []string
	for _, pod := range pods.Items {
		if pod.Status.Phase == corev1.PodRunning {
			podIPs = append(podIPs, pod.Status.PodIP)
		}
	}

	// Return the newest pod for scale-down (simple strategy)
	if len(podIPs) > 0 {
		return []string{podIPs[len(podIPs)-1]}, nil
	}

	return []string{}, nil
}

// CleanupRouting removes routing configuration for a service
func (m *Manager) CleanupRouting(ctx context.Context, grpcScaler *grpcv1.GRPCScaler) error {
	key := fmt.Sprintf("%s/%s", grpcScaler.Namespace, grpcScaler.Spec.Service)
	
	m.mutex.Lock()
	defer m.mutex.Unlock()

	// Stop health checker
	if pool, exists := m.activeConnections[key]; exists {
		if pool.HealthChecker != nil {
			close(pool.HealthChecker.stopCh)
		}

		// Close all connections
		pool.mutex.Lock()
		for _, conn := range pool.Connections {
			if conn.GRPCConn != nil {
				conn.GRPCConn.Close()
			}
		}
		pool.mutex.Unlock()

		delete(m.activeConnections, key)
	}

	// Remove drain session
	delete(m.drainingSessions, key)

	return nil
}

// GetLoadBalancer returns the load balancer for a service
func (m *Manager) GetLoadBalancer(serviceName, namespace string) (*LoadBalancer, error) {
	key := fmt.Sprintf("%s/%s", namespace, serviceName)
	
	m.mutex.RLock()
	defer m.mutex.RUnlock()

	if pool, exists := m.activeConnections[key]; exists {
		return &pool.LoadBalancer, nil
	}

	return nil, fmt.Errorf("no load balancer found for service %s/%s", namespace, serviceName)
}

// Start starts the health checking process
func (hc *HealthChecker) Start(ctx context.Context, endpoints []*Endpoint) {
	logger := log.FromContext(ctx)
	ticker := time.NewTicker(hc.Interval)
	defer ticker.Stop()

	for {
		select {
		case <-hc.stopCh:
			logger.Info("Stopping health checker")
			return
		case <-ticker.C:
			for _, endpoint := range endpoints {
				go hc.checkEndpoint(ctx, endpoint)
			}
		}
	}
}

// checkEndpoint performs health check on a single endpoint
func (hc *HealthChecker) checkEndpoint(ctx context.Context, endpoint *Endpoint) {
	result := &HealthResult{
		LastCheck: time.Now(),
		Healthy:   false,
	}

	// Create gRPC connection with timeout
	ctx, cancel := context.WithTimeout(ctx, hc.Timeout)
	defer cancel()

	address := fmt.Sprintf("%s:%d", endpoint.PodIP, endpoint.Port)
	conn, err := grpc.DialContext(ctx, address, 
		grpc.WithTransportCredentials(insecure.NewCredentials()),
		grpc.WithBlock())
	
	if err != nil {
		result.Error = fmt.Sprintf("connection failed: %v", err)
		hc.updateResult(endpoint.PodIP, result)
		return
	}
	defer conn.Close()

	// Perform gRPC health check
	client := grpc_health_v1.NewHealthClient(conn)
	resp, err := client.Check(ctx, &grpc_health_v1.HealthCheckRequest{
		Service: hc.ServicePath,
	})

	if err != nil {
		result.Error = fmt.Sprintf("health check failed: %v", err)
	} else if resp.Status == grpc_health_v1.HealthCheckResponse_SERVING {
		result.Healthy = true
		result.Error = ""
	} else {
		result.Error = fmt.Sprintf("service not serving: %v", resp.Status)
	}

	hc.updateResult(endpoint.PodIP, result)
	endpoint.Healthy = result.Healthy
	endpoint.LastCheck = result.LastCheck
}

// updateResult updates the health check result
func (hc *HealthChecker) updateResult(podIP string, result *HealthResult) {
	hc.Results[podIP] = result
}

// SelectEndpoint selects an endpoint based on load balancing strategy
func (lb *LoadBalancer) SelectEndpoint() *Endpoint {
	lb.mutex.Lock()
	defer lb.mutex.Unlock()

	healthyEndpoints := make([]*Endpoint, 0)
	for _, endpoint := range lb.Endpoints {
		if endpoint.Healthy {
			healthyEndpoints = append(healthyEndpoints, endpoint)
		}
	}

	if len(healthyEndpoints) == 0 {
		return nil
	}

	switch lb.Strategy {
	case "least-connections":
		return lb.selectLeastConnections(healthyEndpoints)
	case "consistent-hash":
		return lb.selectConsistentHash(healthyEndpoints)
	default: // round-robin
		return lb.selectRoundRobin(healthyEndpoints)
	}
}

// selectRoundRobin implements round-robin load balancing
func (lb *LoadBalancer) selectRoundRobin(endpoints []*Endpoint) *Endpoint {
	if len(endpoints) == 0 {
		return nil
	}

	selected := endpoints[lb.nextIndex%len(endpoints)]
	lb.nextIndex++
	return selected
}

// selectLeastConnections implements least-connections load balancing
func (lb *LoadBalancer) selectLeastConnections(endpoints []*Endpoint) *Endpoint {
	if len(endpoints) == 0 {
		return nil
	}

	selected := endpoints[0]
	for _, endpoint := range endpoints[1:] {
		if endpoint.Connections < selected.Connections {
			selected = endpoint
		}
	}
	return selected
}

// selectConsistentHash implements consistent hash load balancing
func (lb *LoadBalancer) selectConsistentHash(endpoints []*Endpoint) *Endpoint {
	// Simple implementation - in production would use proper consistent hashing
	if len(endpoints) == 0 {
		return nil
	}
	return endpoints[0]
}

// GetDrainStatus returns the status of connection draining
func (m *Manager) GetDrainStatus(serviceName, namespace string) (*DrainSession, bool) {
	key := fmt.Sprintf("%s/%s", namespace, serviceName)
	
	m.mutex.RLock()
	defer m.mutex.RUnlock()

	session, exists := m.drainingSessions[key]
	return session, exists
}

// GetConnectionStats returns connection statistics for a service
func (m *Manager) GetConnectionStats(serviceName, namespace string) map[string]interface{} {
	key := fmt.Sprintf("%s/%s", namespace, serviceName)
	
	m.mutex.RLock()
	defer m.mutex.RUnlock()

	pool, exists := m.activeConnections[key]
	if !exists {
		return nil
	}

	pool.mutex.RLock()
	defer pool.mutex.RUnlock()

	stats := map[string]interface{}{
		"total_connections": len(pool.Connections),
		"healthy_endpoints": 0,
		"active_streams":    int32(0),
		"endpoints":         len(pool.LoadBalancer.Endpoints),
	}

	for _, conn := range pool.Connections {
		stats["active_streams"] = stats["active_streams"].(int32) + conn.ActiveStreams
	}

	for _, endpoint := range pool.LoadBalancer.Endpoints {
		if endpoint.Healthy {
			stats["healthy_endpoints"] = stats["healthy_endpoints"].(int) + 1
		}
	}

	return stats
}
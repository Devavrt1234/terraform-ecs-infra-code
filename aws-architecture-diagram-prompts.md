# AWS Architecture Diagram Prompts for Amazon Q CLI with MCP

This document contains prompts for generating AWS architecture diagrams using Amazon Q CLI with the AWS Diagram MCP server, based on our complete Terraform ECS microservices infrastructure.

## Setup Instructions

Before generating diagrams, ensure you have:

1. **Amazon Q CLI installed**: Follow the installation guide in the AWS blog post
2. **MCP servers configured**: The `~/.aws/amazonq/mcp.json` file is already set up
3. **Python 3.10+** and **uv** installed for MCP servers
4. **GraphViz** installed for diagram generation

## Architecture Diagram Prompts

### 1. Complete ECS Microservices Architecture

```
Create a comprehensive AWS ECS microservices architecture diagram that includes:

NETWORK LAYER:
- VPC spanning 2 availability zones (us-east-1a, us-east-1b) with CIDR 10.0.0.0/16
- Public subnets (10.0.1.0/24, 10.0.2.0/24) with Internet Gateway
- Private subnets (10.0.3.0/24, 10.0.4.0/24) with NAT Gateways
- Route tables and VPC Flow Logs

SECURITY LAYER:
- AWS GuardDuty for threat detection
- AWS Inspector for vulnerability scanning
- AWS CloudTrail for audit logging
- AWS KMS for encryption key management
- IAM roles for ECS tasks and services
- Security groups for ALB, frontend, and backend tiers

COMPUTE LAYER:
- Application Load Balancer in public subnets
- ECS Fargate cluster with auto-scaling
- Frontend ECS services (nginx containers) in private subnets
- Backend ECS services (API containers) in private subnets
- CloudWatch logging for all services

DATABASE LAYER:
- MongoDB Atlas M10 cluster connected via VPC peering
- AWS Secrets Manager for database credentials
- Private connectivity between ECS and MongoDB

CI/CD PIPELINE:
- GitHub source repository
- Amazon ECR for container images
- AWS CodeBuild for container building
- AWS CodePipeline for deployment orchestration
- Automated deployments to ECS services

MONITORING:
- CloudWatch dashboards and metrics
- SNS topics for alerting
- CloudWatch alarms for CPU, memory, and error rates
- Log aggregation and insights

Please check AWS documentation for best practices and ensure the diagram follows AWS Well-Architected Framework principles. Include proper labeling, color coding by service category, and clear connection flows between components.
```

### 2. Network Architecture Focus

```
Create a detailed AWS VPC network architecture diagram showing:

- Multi-AZ VPC (10.0.0.0/16) spanning us-east-1a and us-east-1b
- Public subnets with Application Load Balancer and Internet Gateway
- Private subnets with ECS Fargate services and NAT Gateways
- Route tables showing traffic flow patterns
- Security groups with port configurations (80/443 for ALB, 8080 for apps)
- VPC Flow Logs for network monitoring
- Network ACLs for additional security
- VPC Peering connection to MongoDB Atlas with proper routing

Include security best practices from AWS documentation and clearly show the network isolation between public and private tiers. Label all CIDR blocks and show the connection flow from internet users to the application services.
```

### 3. Security Architecture Focus

```
Create an AWS security architecture diagram highlighting:

IDENTITY & ACCESS:
- IAM roles for ECS task execution and application access
- Service-linked roles for AWS services
- Least privilege access policies

THREAT DETECTION:
- AWS GuardDuty with S3, Kubernetes, and malware protection enabled
- AWS Inspector V2 for container and EC2 scanning
- AWS CloudTrail for comprehensive API logging

DATA PROTECTION:
- AWS KMS encryption key with automatic rotation
- Encryption in transit (HTTPS/TLS) and at rest
- AWS Secrets Manager for database credentials
- S3 bucket encryption for CloudTrail and CodePipeline artifacts

NETWORK SECURITY:
- Security groups with minimal required ports
- NACLs for subnet-level protection
- VPC Flow Logs for traffic analysis
- Private subnets for application and database tiers

Check AWS Security Best Practices documentation and include compliance considerations. Show the security boundaries and data flow with proper encryption indicators.
```

### 4. CI/CD Pipeline Focus

```
Create an AWS DevOps CI/CD pipeline diagram showing:

SOURCE CONTROL:
- GitHub repository as the source
- Branch-based development workflow

BUILD PIPELINE:
- AWS CodePipeline with 4 stages (Source, Build, Deploy Frontend, Deploy Backend)
- AWS CodeBuild for containerization with Docker
- Amazon ECR for container image storage with vulnerability scanning
- Automated image lifecycle policies

DEPLOYMENT:
- Blue/green deployment strategy to ECS Fargate
- Separate pipelines for frontend and backend services
- Health checks and rollback mechanisms
- Container image promotion through environments

MONITORING:
- CloudWatch integration for build and deployment metrics
- SNS notifications for pipeline status
- Integration with monitoring dashboards

Include AWS DevOps best practices from documentation, showing the complete flow from code commit to production deployment. Label all stages and include timing indicators for the deployment process.
```

### 5. Monitoring & Observability Focus

```
Create an AWS monitoring and observability architecture diagram showing:

METRICS & DASHBOARDS:
- CloudWatch dashboards for ECS services, ALB, and infrastructure
- Custom metrics for application performance
- Real-time monitoring of CPU, memory, and request patterns

ALERTING:
- CloudWatch alarms for high CPU/memory utilization
- ALB response time and error rate monitoring
- SNS topics for email and Slack notifications
- Escalation policies for critical alerts

LOGGING:
- Centralized logging with CloudWatch Logs
- Log groups for ECS tasks, ALB access logs, and VPC Flow Logs
- Log retention policies and cost optimization
- CloudWatch Logs Insights for log analysis

TRACING (if applicable):
- AWS X-Ray for distributed tracing
- Performance bottleneck identification
- Service map visualization

Include AWS monitoring best practices and show how observability data flows from applications to monitoring systems. Label retention periods and include cost optimization considerations.
```

## Usage Instructions

1. **Start Amazon Q CLI**:
   ```bash
   q chat
   ```

2. **Copy and paste any of the prompts above**

3. **Amazon Q CLI will**:
   - Use the AWS Documentation MCP server to check best practices
   - Use the AWS Diagram MCP server to generate Python code
   - Create and save the diagram as PNG/SVG

4. **Generated diagrams will be saved in**:
   - Default: `./generated-diagrams/` directory
   - Custom location can be specified in prompts

## Expected Outputs

Each prompt will generate:
- **Professional AWS architecture diagram** with official AWS icons
- **Best practices compliance** verified against AWS documentation
- **Clear labeling** and logical grouping of components
- **Proper color coding** by service category
- **Connection flows** showing data and traffic patterns

## Customization Options

You can modify the prompts to:
- **Change output format**: Add "as SVG format" to prompts
- **Adjust styling**: Specify colors, shapes, or layout preferences
- **Focus on specific aspects**: Emphasize certain components or flows
- **Add annotations**: Include specific labels or explanations

## Integration with Terraform

These diagrams represent the exact infrastructure defined in our Terraform modules:
- All services and configurations match the Terraform code
- Resource relationships reflect the module dependencies
- Security configurations align with the security module settings
- Network design matches the VPC module specifications

The diagrams serve as visual documentation of the Terraform-managed infrastructure and can be used for stakeholder presentations, compliance documentation, and implementation guidance.
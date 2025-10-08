# 🚀 Complete Deployment Guide

## Overview

This project provides a production-ready infrastructure setup for deploying a monolithic Node.js application on AWS using:

- **ECS Fargate** for containerized application hosting
- **RDS PostgreSQL** for the database (t3.small)
- **Application Load Balancer** with health checks
- **WAF** with managed security rules
- **CloudWatch** monitoring and alerting
- **Auto-scaling** capabilities
- **VPC** with public/private subnets

## Prerequisites

- AWS CLI configured with appropriate permissions
- Docker installed
- Terraform >= 1.0 (for Terraform deployment)
- Terragrunt >= 0.45 (for Terragrunt deployment)
- Node.js >= 18 (for local development)

## 🏗️ Infrastructure Architecture

```
Internet → WAF → ALB → ECS Fargate → RDS PostgreSQL
                  ↓
              CloudWatch Monitoring
```

## 📂 Project Structure

```
terraform-warp-terragrunt-ecs-rds-waf-alb-demo/
├── README.md
├── DEPLOYMENT_GUIDE.md
├── deploy.sh
├── sample-app/                 # Node.js application
│   ├── Dockerfile
│   ├── package.json
│   └── app.js
├── terraform/                  # Terraform configuration
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── terraform.tfvars.example
│   └── modules/
│       ├── networking/
│       ├── rds/
│       ├── ecs/
│       ├── alb/
│       ├── waf/
│       └── monitoring/
└── terragrunt/                 # Terragrunt configuration
    ├── terragrunt.hcl
    └── environments/dev/
        ├── terragrunt.hcl
        └── env.hcl
```

## 🚀 Terraform Deployment

### Step 1: Configure Variables

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:
```hcl
# Project Configuration
project_name = "your-project-name"
app_name     = "your-app-name" 
environment  = "dev"
aws_region   = "us-east-1"

# ECS Configuration
ecs_task_cpu    = 256
ecs_task_memory = 512

# Database Configuration
db_instance_class = "db.t3.small"
```

### Step 2: Deploy Infrastructure

```bash
# Initialize Terraform
terraform init

# Plan the deployment
terraform plan

# Apply the configuration
terraform apply
```

### Step 3: Deploy Application

```bash
# Make the deploy script executable
chmod +x ../deploy.sh

# Deploy the application
../deploy.sh -p your-project-name -a your-app-name
```

## 🏗️ Terragrunt Deployment

### Step 1: Set Environment Variables

```bash
export PROJECT_NAME="your-project-name"
export ENVIRONMENT="dev"
export AWS_REGION="us-east-1"
```

### Step 2: Update Configuration

Edit `terragrunt/environments/dev/terragrunt.hcl`:
```hcl
inputs = {
  project_name = "your-project-name"
  app_name     = "your-app-name"
  # ... other configuration
}
```

### Step 3: Deploy with Terragrunt

```bash
cd terragrunt/environments/dev

# Plan the deployment
terragrunt plan

# Apply the configuration
terragrunt apply
```

## 📱 Application Features

The sample Node.js application includes:

- **Health Check Endpoint**: `/health`
- **User Management API**: 
  - GET `/api/users` - List all users
  - GET `/api/users/:id` - Get user by ID  
  - POST `/api/users` - Create new user
  - PUT `/api/users/:id` - Update user
  - DELETE `/api/users/:id` - Delete user

### API Examples

```bash
# Health check
curl http://your-alb-url/health

# Get all users
curl http://your-alb-url/api/users

# Create a new user
curl -X POST http://your-alb-url/api/users \
  -H "Content-Type: application/json" \
  -d '{"name":"John Doe","email":"john@example.com"}'
```

## 🔧 Configuration Options

### ECS Task Sizing

| Size | CPU | Memory | Use Case |
|------|-----|--------|----------|
| Small | 256 | 512 MB | Development/Testing |
| Medium | 512 | 1024 MB | Small production apps |
| Large | 1024 | 2048 MB | Production apps |

### Database Sizing

| Instance | vCPUs | Memory | Use Case |
|----------|-------|--------|----------|
| db.t3.micro | 2 | 1 GB | Development |
| db.t3.small | 2 | 2 GB | Small production |
| db.t3.medium | 2 | 4 GB | Medium production |

### Cost Optimization Options

- `single_nat_gateway = true` - Use one NAT Gateway (saves ~$45/month)
- `enable_fargate_spot = true` - Use Spot instances (save up to 70%)
- `enable_vpc_endpoints = false` - Disable VPC endpoints (save data transfer costs)

## 🔐 Security Features

- **WAF Protection**: SQL injection, XSS, rate limiting
- **Private Subnets**: Application runs in private subnets
- **Security Groups**: Least privilege access rules
- **Secrets Management**: Database credentials in AWS Secrets Manager
- **Encryption**: RDS and ECS logs encrypted with KMS

## 📊 Monitoring & Alerts

### CloudWatch Dashboards
- ALB metrics (request count, response time, errors)
- ECS metrics (CPU, memory utilization)
- RDS metrics (CPU, connections, storage)

### Automatic Alerts
- High CPU/memory usage on ECS tasks
- High response times on ALB
- Database connection issues
- Low storage space on RDS

### Health Checks
- ALB health checks every 30 seconds
- ECS container health checks
- Database connection monitoring

## 🛠️ Maintenance & Updates

### Application Updates

Use the deployment script:
```bash
./deploy.sh -p your-project-name -a your-app-name
```

Or manually:
```bash
# Build and push new image
docker build -t $ECR_URL:latest ./sample-app
docker push $ECR_URL:latest

# Update ECS service
aws ecs update-service --cluster $CLUSTER --service $SERVICE --force-new-deployment
```

### Infrastructure Updates

```bash
# Terraform
terraform plan
terraform apply

# Terragrunt
terragrunt plan
terragrunt apply
```

## 📋 Troubleshooting

### Common Issues

**ECS Tasks Failing to Start**
```bash
# Check ECS service events
aws ecs describe-services --cluster $CLUSTER --services $SERVICE

# Check task logs
aws logs tail /ecs/$PROJECT-$ENV/$APP --follow
```

**Database Connection Issues**
```bash
# Verify security groups allow port 5432
# Check secrets manager for correct credentials
aws secretsmanager get-secret-value --secret-id $SECRET_ARN
```

**Load Balancer 503 Errors**
```bash
# Check target group health
aws elbv2 describe-target-health --target-group-arn $TG_ARN

# Verify health check endpoint responds
curl http://container-ip:3000/health
```

### Useful Commands

```bash
# Get ALB URL
aws elbv2 describe-load-balancers --names "$PROJECT-$ENV-alb" --query 'LoadBalancers[0].DNSName'

# Check ECS service status
aws ecs describe-services --cluster $CLUSTER --services $SERVICE

# View application logs
aws logs tail /ecs/$PROJECT-$ENV/$APP --follow

# Get database endpoint
aws rds describe-db-instances --db-instance-identifier $DB_ID
```

## 🗑️ Cleanup

To avoid ongoing costs, destroy resources when done:

```bash
# Terraform
terraform destroy

# Terragrunt
terragrunt destroy
```

## 💰 Cost Estimation

### Development Environment (~$25-50/month)
- ECS Fargate (1 task): ~$10-15
- RDS db.t3.micro: ~$12-15  
- NAT Gateway: ~$32
- ALB: ~$16
- CloudWatch: ~$1-5

### Production Environment (~$100-200/month)
- ECS Fargate (2+ tasks): ~$30-60
- RDS db.t3.small: ~$25-30
- NAT Gateway: ~$32-65 (depends on AZ setup)
- ALB: ~$16
- CloudWatch: ~$5-10
- Data transfer: ~$10-20

## 🎯 Next Steps

1. **Set up CI/CD**: Integrate with GitHub Actions or AWS CodePipeline
2. **Add SSL Certificate**: Use AWS Certificate Manager for HTTPS
3. **Set up Monitoring**: Configure alerts and notifications
4. **Backup Strategy**: Set up automated RDS snapshots
5. **Security Hardening**: Enable GuardDuty, Security Hub
6. **Performance Optimization**: Set up CloudFront CDN

## 📞 Support

For issues or questions:
1. Check the troubleshooting section
2. Review AWS CloudWatch logs
3. Consult AWS documentation
4. Open an issue in your project repository

---

**Happy Deploying!** 🚀
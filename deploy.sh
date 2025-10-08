#!/bin/bash

# Deployment script for the ECS application
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
REGION="us-east-1"
ENVIRONMENT="dev"

# Help function
show_help() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -p, --project-name    Project name (required)"
    echo "  -a, --app-name        Application name (required)"
    echo "  -r, --region          AWS region (default: us-east-1)"
    echo "  -e, --environment     Environment (default: dev)"
    echo "  -h, --help            Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 -p my-webapp -a node-api"
    echo "  $0 --project-name my-webapp --app-name node-api --region us-west-2"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -p|--project-name)
            PROJECT_NAME="$2"
            shift 2
            ;;
        -a|--app-name)
            APP_NAME="$2"
            shift 2
            ;;
        -r|--region)
            REGION="$2"
            shift 2
            ;;
        -e|--environment)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -h|--help)
            show_help
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            show_help
            exit 1
            ;;
    esac
done

# Check required parameters
if [[ -z "$PROJECT_NAME" ]]; then
    echo -e "${RED}Error: Project name is required${NC}"
    show_help
    exit 1
fi

if [[ -z "$APP_NAME" ]]; then
    echo -e "${RED}Error: App name is required${NC}"
    show_help
    exit 1
fi

echo -e "${BLUE}🚀 Starting deployment for $PROJECT_NAME-$APP_NAME${NC}"
echo -e "${BLUE}Region: $REGION, Environment: $ENVIRONMENT${NC}"

# Get ECR repository URL
ECR_REPO="${PROJECT_NAME}-${APP_NAME}"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_URL="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com/${ECR_REPO}"

echo -e "${YELLOW}📦 Building Docker image...${NC}"

# Build Docker image
if [[ -f "sample-app/Dockerfile" ]]; then
    cd sample-app
    docker build -t "${ECR_URL}:latest" .
    cd ..
    echo -e "${GREEN}✅ Docker image built successfully${NC}"
else
    echo -e "${RED}❌ Dockerfile not found in sample-app directory${NC}"
    exit 1
fi

echo -e "${YELLOW}🔐 Authenticating with ECR...${NC}"

# Authenticate Docker to ECR
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $ECR_URL

echo -e "${YELLOW}⬆️  Pushing image to ECR...${NC}"

# Push image to ECR
docker push "${ECR_URL}:latest"

echo -e "${GREEN}✅ Image pushed successfully to ECR${NC}"

echo -e "${YELLOW}🔄 Updating ECS service...${NC}"

# Get ECS cluster and service names
CLUSTER_NAME="${PROJECT_NAME}-${ENVIRONMENT}"
SERVICE_NAME="${PROJECT_NAME}-${ENVIRONMENT}-${APP_NAME}"

# Force new deployment
aws ecs update-service \
    --cluster $CLUSTER_NAME \
    --service $SERVICE_NAME \
    --force-new-deployment \
    --region $REGION

echo -e "${GREEN}✅ ECS service update initiated${NC}"

echo -e "${YELLOW}⏳ Waiting for deployment to complete...${NC}"

# Wait for service to be stable
aws ecs wait services-stable \
    --cluster $CLUSTER_NAME \
    --services $SERVICE_NAME \
    --region $REGION

echo -e "${GREEN}🎉 Deployment completed successfully!${NC}"

# Get ALB URL
ALB_DNS=$(aws elbv2 describe-load-balancers \
    --names "${PROJECT_NAME}-${ENVIRONMENT}-alb" \
    --region $REGION \
    --query 'LoadBalancers[0].DNSName' \
    --output text 2>/dev/null || echo "")

if [[ -n "$ALB_DNS" && "$ALB_DNS" != "None" ]]; then
    echo -e "${BLUE}🌐 Application URL: http://$ALB_DNS${NC}"
    echo -e "${BLUE}🔍 Health Check: http://$ALB_DNS/health${NC}"
    echo -e "${BLUE}📊 API Endpoints: http://$ALB_DNS/api/users${NC}"
else
    echo -e "${YELLOW}⚠️  Could not retrieve ALB DNS name. Check AWS console for the URL.${NC}"
fi

echo -e "${GREEN}✨ Deployment completed successfully!${NC}"
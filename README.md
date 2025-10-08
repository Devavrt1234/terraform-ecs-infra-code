# Terraform & Terragrunt ECS Deployment with RDS, WAF, and ALB

## Project Structure

```
terraform-warp-terragrunt-ecs-rds-waf-alb-demo/
├── README.md
├── sample-app/
│   ├── Dockerfile
│   ├── package.json
│   └── app.js
├── terraform/
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── terraform.tfvars.example
│   ├── modules/
│   │   ├── networking/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── rds/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── ecs/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── alb/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── waf/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   └── monitoring/
│   │       ├── main.tf
│   │       ├── variables.tf
│   │       └── outputs.tf
│   └── environments/
│       └── dev/
│           ├── main.tf
│           ├── variables.tf
│           └── terraform.tfvars
└── terragrunt/
    ├── terragrunt.hcl
    ├── modules/
    │   ├── networking/
    │   │   └── terragrunt.hcl
    │   ├── rds/
    │   │   └── terragrunt.hcl
    │   ├── ecs/
    │   │   └── terragrunt.hcl
    │   ├── alb/
    │   │   └── terragrunt.hcl
    │   ├── waf/
    │   │   └── terragrunt.hcl
    │   └── monitoring/
    │       └── terragrunt.hcl
    └── environments/
        └── dev/
            ├── terragrunt.hcl
            └── env.hcl
```

## Features

- **Production-ready ECS cluster** with auto-scaling
- **RDS PostgreSQL** database (t3.small)
- **Application Load Balancer** with health checks
- **WAF** with managed security rules
- **CloudWatch monitoring** and alarms
- **VPC with public/private subnets**
- **NAT Gateway** for secure outbound traffic
- **Sample Node.js application** with database connectivity
- **Modular Terraform code** for reusability
- **Terragrunt version** for advanced configuration management

## Deployment Instructions

### Terraform Deployment
1. Navigate to the terraform directory
2. Copy terraform.tfvars.example to terraform.tfvars
3. Update variables in terraform.tfvars
4. Run: `terraform init && terraform plan && terraform apply`

### Terragrunt Deployment
1. Navigate to the terragrunt/environments/dev directory
2. Update env.hcl with your configuration
3. Run: `terragrunt run-all plan && terragrunt run-all apply`

## Customizable Variables

- **project_name**: Name of your project
- **app_name**: Name of your application
- **app_port**: Port your application runs on (default: 3000)
- **ecs_task_cpu**: CPU units for ECS task (256, 512, 1024, etc.)
- **ecs_task_memory**: Memory for ECS task (512, 1024, 2048, etc.)
- **rds_instance_class**: RDS instance size (default: db.t3.small)
- **environment**: Environment name (dev, staging, prod)
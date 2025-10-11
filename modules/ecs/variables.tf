variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "vpc_id" {
  description = "ID of the VPC"
  type        = string
}

variable "private_subnet_ids" {
  description = "List of private subnet IDs"
  type        = list(string)
}

variable "alb_target_group_arn" {
  description = "ARN of the ALB target group"
  type        = string
}

variable "frontend_security_group_id" {
  description = "Security group ID for frontend"
  type        = string
}

variable "backend_security_group_id" {
  description = "Security group ID for backend"
  type        = string
}

variable "execution_role_arn" {
  description = "ARN of the ECS task execution role"
  type        = string
}

variable "task_role_arn" {
  description = "ARN of the ECS task role"
  type        = string
}

variable "frontend_cpu" {
  description = "CPU units for frontend tasks"
  type        = number
  default     = 256
}

variable "frontend_memory" {
  description = "Memory (MiB) for frontend tasks"
  type        = number
  default     = 512
}

variable "backend_cpu" {
  description = "CPU units for backend tasks"
  type        = number
  default     = 512
}

variable "backend_memory" {
  description = "Memory (MiB) for backend tasks"
  type        = number
  default     = 1024
}

variable "frontend_image_uri" {
  description = "Docker image URI for frontend"
  type        = string
  default     = "nginx:latest"
}

variable "backend_image_uri" {
  description = "Docker image URI for backend"
  type        = string
  default     = "httpd:latest"
}
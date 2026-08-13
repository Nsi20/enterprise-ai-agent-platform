# Terraform Infrastructure for Nexora Enterprise AI Agent Platform on AWS

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "environment" {
  type    = string
  default = "production"
}

# S3 Bucket for Enterprise Knowledge Base Documents
resource "aws_s3_bucket" "knowledge_base" {
  bucket        = "nexora-knowledge-base-${var.environment}"
  force_destroy = false

  tags = {
    Name        = "Nexora Knowledge Base"
    Environment = var.environment
  }
}

# ElastiCache Redis Cluster for Router Cache
resource "aws_elasticache_cluster" "router_cache" {
  cluster_id           = "nexora-router-cache"
  engine               = "redis"
  node_type            = "cache.t4g.micro"
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  port                 = 6379
}

# EKS Cluster Placeholder for Microservices
output "knowledge_base_bucket" {
  value = aws_s3_bucket.knowledge_base.bucket
}

output "redis_endpoint" {
  value = aws_elasticache_cluster.router_cache.cache_nodes[0].address
}

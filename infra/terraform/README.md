# Terraform module — reference only

This is an **illustrative** Terraform module for deploying the freight-voice-agents stack to AWS (EKS + RDS + ElastiCache + MSK for OpenCall webhooks).

**Not used in this portfolio demo.** Kept here so reviewers can see how the Docker stack would map to a production cloud deployment.

## Layout

```
main.tf          # VPC + EKS cluster
rds.tf           # Postgres 16 (Multi-AZ)
elasticache.tf   # Redis cluster
qdrant.tf        # Qdrant as StatefulSet on EKS (values from Helm)
outputs.tf
variables.tf
```

## Why this exists

Demonstrates that I think about the full deployment story — networking, state, secrets, observability — not just the application code. A Helm chart alone is not a deploy; this shows the layer beneath.

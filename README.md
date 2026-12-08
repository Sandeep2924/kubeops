# KubeOps: Automated Cloud-Native GitOps & Observability Platform

**Stack:** Kubernetes • Docker • Terraform • ArgoCD • Prometheus • Grafana • GitHub Actions

## Overview

KubeOps is a production-style cloud-native platform demonstrating:
- **Multi-Node AWS EKS Infrastructure (Terraform):** VPC, private/public subnets, managed node groups, and IRSA across `dev`, `staging`, and `prod` environments.
- **Zero-Downtime GitOps Deployments (ArgoCD + Kustomize):** Automated `ApplicationSet` syncing `dev`, `staging`, and `prod` overlays with `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) and `PodDisruptionBudget`.
- **Full-Stack Observability (Prometheus, Alertmanager, Grafana):** ServiceMonitor metrics scraping (`/metrics`), custom Prometheus alerting rules, Slack/incident Alertmanager routing, and Grafana dashboard provisioning.
- **Cluster Security Hardening:** 10 isolated microservice namespaces enforcing `restricted` Pod Security Standards, least-privilege RBAC, default-deny `NetworkPolicy` rules, non-root containers, and Trivy vulnerability scanning in CI.

## Repository Structure

```text
.
├── app/                          # Sample Python microservice with /metrics, /healthz, /readyz
│   ├── Dockerfile
│   ├── main.py
│   └── test_main.py
├── terraform/                    # AWS VPC + EKS IaC
│   ├── environments/{dev,staging,prod}.tfvars
│   ├── main.tf
│   ├── outputs.tf
│   ├── variables.tf
│   └── versions.tf
├── k8s/
│   ├── base/                     # Base Deployment, Service, PDB, Ingress
│   ├── overlays/{dev,staging,prod}/
│   └── security/                 # 10 microservice namespaces, RBAC, NetworkPolicies
├── argocd/                       # AppProject, ApplicationSet, and security baseline App
├── observability/
│   ├── prometheus/               # ServiceMonitor & PrometheusRule
│   ├── alertmanager/             # Alert routing & Slack notifications
│   └── grafana/                  # Dashboard JSON
└── .github/workflows/ci-cd.yaml  # Unit tests, Trivy scan, Terraform & Kustomize validation
```

## Quick Start

### 1. Run Microservice & Tests Locally
```bash
cd app
python -m unittest discover -v
python main.py
```

### 2. Provision AWS EKS Infrastructure
```bash
cd terraform
terraform init
terraform plan -var-file=environments/dev.tfvars
terraform apply -var-file=environments/dev.tfvars
```

### 3. Bootstrap ArgoCD GitOps & Observability
```bash
kubectl apply -f argocd/project.yaml
kubectl apply -f argocd/security-app.yaml
kubectl apply -f argocd/applicationset.yaml
kubectl apply -f observability/prometheus/servicemonitor.yaml
```

# Cost report — NEXUS AI

**Date:** 2026-12-06
**Currency:** USD, region `ap-southeast-2` (Sydney) unless stated.
**Status:** No chargeable resources have been created. Terraform has been
initialised and validated only; `enable_ec2 = false` by default.

> The numbers below are **planning estimates**, not a bill. AWS prices change and
> exclude tax, free-tier credits and data-transfer nuances. Re-check the AWS
> pricing pages before approving an apply.

---

## 1. Cost of what has actually been run

| Item | Cost |
| --- | --- |
| Local Python venv, tests, training, Next.js build | $0 |
| Docker Desktop containers (API, Postgres, Redis, Chroma) | $0 in cloud spend |
| GitHub repository, Actions minutes (public repo) | $0 |
| MLflow filesystem store | $0 |
| **Total cloud spend to date** | **$0.00** |

Electricity and workstation wear are out of scope.

## 2. Optional AWS footprint (Terraform `envs/dev`)

| Resource | Configuration | Unit price (est.) | Monthly (est.) |
| --- | --- | --- | --- |
| EC2 `t3.micro` | 730 h Linux on-demand | $0.0132/h | **$9.64** |
| EBS gp3 root | 8 GB | $0.096/GB-mo | $0.77 |
| ECR | 2 GB private storage | $0.10/GB-mo | $0.20 |
| S3 Standard | 5 GB artifacts | $0.025/GB-mo | $0.13 |
| KMS | 2 customer-managed keys | $1.00/key-mo | $2.00 |
| CloudWatch Logs | 1 GB ingest + 1 GB stored | $0.67/GB ingest | ~$0.70 |
| SNS | email notifications, low volume | free tier | $0.00 |
| Data transfer out | 5 GB internet egress | ~$0.114/GB | $0.57 |
| **Total with EC2 enabled** | | | **≈ $14.00/month** |
| **Total with EC2 disabled** | KMS + S3 + ECR + Logs only | | **≈ $3.60/month** |

Notes
- Public subnets only: **no NAT gateway**, which would otherwise add ~$0.059/h
  (≈ $43/month) plus data processing.
- ECR lifecycle keeps 15 images, bounding storage growth.
- S3 lifecycle expires objects after 365 days and aborts incomplete multipart
  uploads after 7 days.
- KMS keys are the main fixed cost when EC2 is off; they exist only if applied.
- No CloudTrail trail, no VPC flow logs, no ALB, no RDS in the demo environment.

## 3. Deliberately avoided costs

| Service | Why avoided | Approx. monthly cost avoided |
| --- | --- | --- |
| EKS control plane | Demo does not need managed K8s | $73 |
| NAT Gateway | Public subnets + egress-only SG suffice | $43 + data |
| RDS PostgreSQL | Local/container Postgres is enough | $30+ (db.t4g.micro) |
| ALB | Ingress controller / port-forward for demo | $18+ |
| CloudTrail + flow logs | Not required for a reference build | $5–$20 |
| Langfuse stack (ClickHouse) | Not integrated | $0 local, but infra-heavy |

## 4. Scaling scenarios (if the demo grows)

| Scenario | Estimate |
| --- | --- |
| 3 × `t3.small` + 20 GB EBS, same managed services | ≈ $45–$55/month |
| Add EKS + 2 × `t3.medium` nodes + NAT | ≈ $150–$180/month |
| Add RDS Multi-AZ + ALB + WAF | ≈ $300+/month |

These are order-of-magnitude figures for planning; they are not provisioned.

## 5. Cost controls already in code

- `enable_ec2` defaults to `false`; the EC2 instance, EBS volume and CPU alarm are
  all gated by it.
- No `count`-based resources are created for NAT, RDS, EKS or ALB.
- ECR image lifecycle (15) and S3 lifecycle/abort rules limit storage creep.
- Container images are built locally; CI builds are ephemeral.
- Kubernetes demo uses HPA max 5–6 replicas, not a fixed large fleet.

## 6. Approval and teardown

To create the optional EC2 environment (requires **explicit human approval**):

```powershell
cd infra/terraform/envs/dev
Copy-Item terraform.tfvars.example terraform.tfvars
# set enable_ec2 = true only after approving ~$14/month
terraform init
terraform plan -out=dev.tfplan
# review the plan, then:
terraform apply dev.tfplan
```

Recommended guardrails before apply:

1. Create an AWS Budget with a $20/month limit and email alerts at 50/80/100%.
2. Tag every resource (`Project=nexus-ai`, `Environment=dev`) — already in `locals`.
3. Keep `alert_email` set so SNS subscriptions are actionable.

Teardown (destroys billable resources; S3 `force_destroy=false` means objects must
be deleted first):

```powershell
terraform destroy
# then verify:
aws ec2 describe-instances --filters "Name=tag:Project,Values=nexus-ai" `
  --query "Reservations[].Instances[].State.Name" --output text
aws ecr describe-repositories --query "repositories[?starts_with(repositoryName,'nexus-ai')].repositoryName"
```

KMS keys enter a 7-day deletion window. ECR repositories and S3 buckets are
retained unless explicitly removed, to avoid data loss.

## 7. Budget recommendation

| Environment | Monthly budget cap | Alert |
| --- | --- | --- |
| Local only | $0 | n/a |
| AWS dev, EC2 off | $5 | 80% |
| AWS dev, EC2 on | $20 | 50/80/100% |
| Future staging | $150 | 50/80/100% |

**Bottom line:** the delivered platform runs at zero cloud cost; the optional AWS
demo is ~$14/month if approved, and nothing has been applied.

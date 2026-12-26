# Ossi AWS deployment runbook

The infrastructure is prepared for the AWS account already selected by the repository's CDK context. AWS MCP read-only checks found no Ossi/Aether stack, API Gateway API or custom domain, Route 53 hosted zone, issued ACM certificate, or Ossi bootstrap secret in `eu-west-1` or `eu-north-1`. Nothing has been deployed. The current design therefore uses an HTTPS Application Load Balancer directly. It does not replace or sit behind an existing API Gateway in this account.

## Required setup

- A company DNS name for Ossi and an issued ACM certificate in the target region. The CDK default region is `eu-west-1`. Configure the external DNS provider with an alias/CNAME to the ALB DNS output.
- A Secrets Manager secret in that region with JSON keys `email`, `password`, and `name` for the first Ossi administrator. Use a unique password with at least 12 characters.
- A least-privilege deployment role in the correct company account with permissions to create CDK/ECS/RDS/ALB/WAF/Backup/Secrets Manager resources. Do not deploy while the AWS connection resolves to the account root principal.
- An operational email address for alarms. Production synthesis fails unless `OSSI_ALARM_EMAIL` is set. Confirm the SNS subscription from the recipient inbox before launch.
- Approval of the estimated AWS cost. The plan includes an ALB, two Fargate tasks, NAT/VPC, PostgreSQL, WAF, and retained backups.

## Stage 1 — Review and synthesize

From the repository root, set the certificate and bootstrap secret ARN in the shell or CI environment. Keep the bootstrap values in Secrets Manager.

```sh
export CDK_DEFAULT_REGION=eu-west-1
export OSSI_DOMAIN_NAME=ossi.example.com
export ACM_CERTIFICATE_ARN=arn:aws:acm:eu-west-1:<account>:certificate/<id>
export OSSI_BOOTSTRAP_ADMIN_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:<account>:secret:<name>-<suffix>
# Required for production. The recipient must confirm the SNS email subscription.
export OSSI_ALARM_EMAIL=ops@example.com
cd infra/cdk
npm ci
npm run build
npx cdk synth --strict
```

Inspect the synthesized template and cost-impacting resources. Production uses the new `OssiProduction` stack. Before any deployment, check the intended account for old Aether CRM resources that could share data or names.

## Stage 2 — Diff and deploy

Run a change preview against the intended account before deployment.

```sh
npx cdk diff OssiProduction
npx cdk deploy OssiProduction
```

CI should set `OSSI_DEPLOY_ENV=ci` and a reserved `.test` alarm address for synthesis only. This creates a non-production stack name and must never be deployed.

The CDK Docker asset builds the Ossi image for Linux AMD64 and publishes it as part of deployment. The service uses private PostgreSQL, HTTPS-only ALB, a WAF login rate limit, and 35-day AWS Backup retention. Store outputs and alarms in the operations runbook. All five CloudWatch alarms publish to an SNS topic. Email notifications remain inactive until the subscription is confirmed. The bootstrap secret must remain available to ECS on future task restarts. After bootstrap, rotate its password and update the secret value instead of deleting the secret or removing its task reference.

For staging, set `OSSI_DEPLOY_ENV=staging` and use separate certificate and bootstrap secret values. Keep live customer data in production only.

## Stage 3 — Verify before importing customer data

1. Open the `OssiUrl` output and confirm the login page loads over HTTPS.
2. Sign in with the bootstrap administrator account and confirm a company-list request succeeds.
3. Create one synthetic company, contact, call, and follow-up. Confirm the organization boundary and assigned role.
4. Check ALB, ECS, WAF, RDS, backup, and alarm-delivery status in CloudWatch and SNS.
5. Restore an AWS Backup recovery point into an isolated test database and verify the Ossi schema and records.
6. Confirm the team roster and permissions, rotate the bootstrap password in Secrets Manager, then import a verified staging sample.
7. Complete the rollback drill before production sales data is loaded.

Do not run `cdk deploy` until the certificate, bootstrap secret, account, region, and cost are confirmed. The infrastructure has only been synthesized locally so far.

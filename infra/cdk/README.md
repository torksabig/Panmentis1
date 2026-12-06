# Company controlled AWS workspace

This CDK stack now defines a **single-company deployment foundation** for the
Panmentis Flask app. It creates Cognito-hosted MFA sign-in, an HTTPS Application
Load Balancer with Cognito authentication, two web tasks, a separate worker, private
PostgreSQL, Secrets Manager integration, CloudWatch logs, and RDS automated backups.
The web and worker use the same PostgreSQL database. The deployment is not a
multi-tenant service and does not include Twenty itself.

The stack has not been deployed or exercised in a company AWS account. Treat it as
an implementation candidate until the synthesis, account-specific deployment,
employee login, two-user persistence, backup restore, and rollback steps below have
been completed.

## Requirements

- An AWS account and profile controlled by the company.
- Docker, Node.js, npm, AWS CLI, and CDK v2.
- An ACM certificate in the deployment region for the intended workspace hostname.
- A DNS name controlled by the company. Configure it to point to the ALB DNS output
  after deployment. `PUBLIC_BASE_URL` must be that HTTPS URL.
- A unique Cognito hosted-domain prefix in the deployment region.

The VPC creates one NAT gateway for private application egress. RDS is private,
encrypted, deletion-protected, and configured for 14 days of automated backups.
ALB, Fargate, NAT, RDS, Cognito email/MFA delivery, and model inference have AWS
charges. Review the account's estimates and quotas before deployment.

## Required deployment settings

```sh
export AWS_PROFILE=panmentis
export CDK_DEFAULT_REGION=eu-north-1
export ACM_CERTIFICATE_ARN=arn:aws:acm:eu-north-1:123456789012:certificate/replace-me
export PUBLIC_BASE_URL=https://crm.example.com
export COGNITO_DOMAIN_PREFIX=panmentis-company-unique
```

The certificate must already be issued and validated for `PUBLIC_BASE_URL`. The
Cognito prefix must be unique within its AWS region. Do not enter credentials in
source files or commit `.env`.

## Synthesize and deploy

```sh
aws sts get-caller-identity --profile "$AWS_PROFILE"
cd infra/cdk
npm ci
npx cdk bootstrap "aws://$(aws sts get-caller-identity --profile "$AWS_PROFILE" --query Account --output text)/$CDK_DEFAULT_REGION" --profile "$AWS_PROFILE"
npx cdk synth --strict
npx cdk diff
npx cdk deploy --require-approval broadening
```

CDK builds the Docker image from the repository root and publishes it to a
CDK-managed ECR asset repository. The Docker build excludes local databases,
research datasets, generated output, tests, and local secret files. The app creates
its tables idempotently when it starts; there is not yet a versioned migration
framework. Back up the database before app upgrades and use a deployment rollback
if the new service fails its health check.

After deployment, create the DNS alias/CNAME for `PUBLIC_BASE_URL` using the
`LoadBalancerDns` output. The certificate and DNS must match that URL for sign-in
callbacks and HTTPS to work. HTTP requests redirect to HTTPS. The ALB authenticates
every application path through Cognito; its target health check goes directly to
`/health/local`, which returns only a minimal status.

## Employee access

Self-sign-up is disabled and MFA is required. Create each employee from the company
AWS profile; Cognito sends the invitation and temporary password to the email address:

```sh
aws cognito-idp admin-create-user \
  --user-pool-id <UserPoolId output> \
  --username employee@example.com \
  --user-attributes Name=email,Value=employee@example.com Name=email_verified,Value=true \
  --desired-delivery-mediums EMAIL \
  --profile "$AWS_PROFILE" \
  --region "$CDK_DEFAULT_REGION"
```

Users finish password setup and configure MFA through the Cognito sign-in page.
Anyone authenticated in this dedicated company pool can access this single-company
workspace; fine-grained application roles and multi-company isolation are not
implemented.

## Twenty connection

Twenty stays a separate CRM service. For a remote Twenty workspace, set its HTTPS
origin and a least-privilege API key in Secrets Manager, then set before synthesis:

```sh
export TWENTY_BASE_URL=https://twenty.example.com
export TWENTY_API_KEY_SECRET_ARN=arn:aws:secretsmanager:eu-north-1:123456789012:secret:twenty-readonly-abc123
```

The secret value must be the API key as plain text. The key is injected only into the
Panmentis web and worker containers; it is never returned to the browser. The app
uses read-only Companies and metadata endpoints. When the connection is configured,
the task may receive the `search_twenty_companies` tool, which searches company name
and domain. It cannot change Twenty records. A Twenty instance on a developer's
`localhost` is not reachable from AWS; host it in a network the VPC can reach and use
HTTPS.

For the optional read-only Notion CRM snapshot, store the integration token in
Secrets Manager and set `NOTION_TOKEN_SECRET_ARN` before synthesis. The token is
injected only into the web containers. Share the required Notion data sources with
that integration. The app keeps the latest snapshot in the shared PostgreSQL
database; it does not write to Notion.

## Kimi MCP or Bedrock inference

Demo mode is the default and makes no inference requests. For the existing company
Kimi MCP route, create a Secrets Manager secret containing the MCP bearer token, then
configure:

```sh
export BRAIN_MODEL_MODE=kimi_mcp
export KIMI_MCP_TOKEN_SECRET_ARN=arn:aws:secretsmanager:eu-north-1:123456789012:secret:kimi-mcp-token-abc123
export KIMI_MCP_ENDPOINT=https://your-company-kimi-mcp.example/mcp
export BRAIN_MCP_CALL_USD=0.02
```

Set `BRAIN_MCP_CALL_USD` to a conservative per-call reservation based on the MCP
service's actual charge. The Kimi MCP response does not return token usage to this
app, so the app enforces its configured fixed per-call reservation, task/daily
budgets, maximum calls, and output/input limits; it cannot reconcile provider usage.
The token is injected only into application containers and is not included in the
image.

Alternatively, set `BRAIN_MODEL_MODE=bedrock` with `BEDROCK_MODEL_ID`, the exact
`BEDROCK_MODEL_ARN`, and verified input/output USD per-million-token prices. The task
role is restricted to that model ARN. The selected model must support Converse and
CountTokens. Do not configure both model modes.

## Data, recovery, and known gaps

- RDS is encrypted, private, deletion-protected, and retains automated backups for
  14 days. Use RDS point-in-time restore to a new instance for recovery; update the
  service database endpoint/secret and redeploy after verifying the restored data.
- Restore exercises are not automated or yet verified. Document the restore time,
  validate task/artifact counts and company CRM snapshots, and retain the original
  database until recovery is accepted.
- The user pool is retained if the stack is removed. RDS deletion protection and
  stack termination protection intentionally prevent casual destruction.
- Employee login is enforced at the ALB, and the Flask app requires the ALB-injected
  identity header in `AUTH_MODE=alb`. The ECS service is private to the load balancer.
- The first AWS deploy must be reviewed in its company account. This repository does
  not know the company's certificate, DNS, Cognito prefix, Twenty endpoint/API key,
  Kimi secret ARN, or approved model/cost settings.
- This is not a production-readiness claim: there is no versioned database migration
  tool, role/permission UI, automated backup restore, WAF, audit export, or external
  security review. See [issue #3](https://github.com/torksabig/Panmentis1/issues/3).

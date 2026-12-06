# AWS infrastructure draft

This CDK stack is an **incomplete deployment sketch**, not a working team
workspace. The application still uses local SQLite, rejects non-local requests,
and does not enforce Cognito authentication. The stack also starts two app tasks,
so local SQLite state would diverge between tasks. Follow
[issue #3](https://github.com/torksabig/Panmentis1/issues/3) before deploying any
company data. Do not deploy this stack for employee use yet.

## Configuration represented in the draft

- `CDK_DEFAULT_ACCOUNT`: AWS account selected by the CDK CLI credentials/profile.
- `CDK_DEFAULT_REGION`: AWS deployment region. Defaults to `eu-north-1` in
  `bin/aether-crm.ts` if the CDK CLI has not set it.
- `ACM_CERTIFICATE_ARN`: required ACM certificate ARN for the public load balancer.
  The certificate must be issued/validated for the intended domain and be in the
  deployment region. Synthesis fails when this is missing. The ALB listens on 443
  and redirects HTTP to HTTPS.

The current application container receives `CRM_AUTH_MODE=cognito` and
`BRAIN_MODEL_MODE=demo`; it does not yet consume those authentication settings.
The generated RDS secret is passed as `CRM_DATABASE_SECRET`, but the application
does not use it. Bedrock model ID/prices and a usable sign-in flow are not wired
into this stack. The Cognito user pool is created with self sign-up disabled and
MFA required; an administrator onboarding process is not implemented.

## Synthesis only

Use the AWS profile that owns the target account and a certificate already
provisioned in ACM:

```sh
cd infra/cdk
npm ci
AWS_PROFILE=panmentis \
CDK_DEFAULT_REGION=eu-north-1 \
ACM_CERTIFICATE_ARN=arn:aws:acm:eu-north-1:123456789012:certificate/replace-me \
npx cdk synth --strict
```

Replace the example profile, region, and certificate with values for your own
account. Synthesis only renders a CloudFormation template; it does not prove that
the app works online. Do not run `cdk deploy` until issue #3 is resolved and the
deployment has been verified with non-production data.

No AWS account credentials or secrets belong in this repository. Prefer an
AWS profile or short-lived role session and keep application credentials in
AWS Secrets Manager or the relevant provider's credential chain.

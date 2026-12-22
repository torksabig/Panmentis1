# Ossi MCP workflow

Use MCPs for bounded reviews and infrastructure inspection. Keep code changes and final verification in the checked-out repository.

## 1. Understand the change

Ask Codex to inspect the relevant Ossi files and define the smallest change plus its tests. Avoid sending customer records, passwords, session secrets, or AWS credentials to model tools.

## 2. Choose a model for the work

- Use Kimi K3 or Qwen3 Next for a design or data-model review.
- Use Devstral 2 for a complex code review or refactor when the repository is available to the agent.
- Use Qwen3 Coder for a focused Python debugging question.
- Use the official AWS MCP for AWS account inventory, service configuration, and deployment operations. A language model should not replace AWS service validation.

For code questions through a model MCP, provide only the relevant patch or selected files, state that the action is read-only when reviewing, and require findings to include file and line evidence. Apply accepted changes locally and run the project's tests.

## 3. Check AWS before changing infrastructure

Use AWS MCP read operations first. Confirm the AWS identity, region, CloudFormation stacks, API Gateway APIs and domains, Route 53 zones, ACM certificates, and Secrets Manager secret metadata. Never expose secret values in chat or model prompts.

The latest inventory checked all 17 enabled AWS regions. It found no Ossi stack, matching ACM certificate, or Ossi bootstrap secret, and no Route 53 hosted zones. Cloudflare CLI inventory showed access only to an unrelated domain zone. `panmentis.com` DNS resolves to Cloudflare nameservers, but the zone is not available in the connected Cloudflare account. The deployment remains a proposed direct ALB deployment and needs DNS validation through the domain's actual DNS account.

AWS MCP identity check reports the root principal. Do not deploy the company service or create team/IAM access while the connector is using root. Configure an approved least-privilege deployment role and verify that identity with AWS MCP first.

## 4. Validate before deployment

Run the backend tests, frontend type-check/build, PostgreSQL integration tests, CDK TypeScript build, and CDK synth. Review synthesized resources and cost. The stack defines 90-day application log retention and CPU, free-storage, target 5xx, and unhealthy-target alarms. Configure alarm notification recipients separately. Confirm AWS identity and region through AWS MCP, then run `cdk diff` before deployment. Deploy only after DNS access, the domain certificate, bootstrap secret, account, and cost are confirmed.

The current AWS MCP exposes AWS service APIs through boto3 but has no CDK asset publishing command. CDK must publish the local Docker image to ECR and create CloudFormation assets, so use the CDK CLI for `bootstrap`, `diff`, and `deploy` after confirming the account and parameters through AWS MCP. Use AWS MCP for resource inventory and deployment verification. Do not pass bootstrap passwords or session secrets to Kimi.

## 5. Verify the deployed service

Use AWS MCP to check ECS service/task health, ALB target health, WAF metrics, RDS status, and Backup recovery points. Verify Ossi login and a harmless read-only API call. Keep live customer imports out until restore and rollback checks pass.

## Current workspace limitation

The Kimi repository-agent MCP rejected this workspace because its path is outside that agent's allowed roots. Use a direct Kimi review with a selected diff, or configure an allowed workspace root before asking the repository agent to inspect files. AWS MCP read-only inventory did run successfully.

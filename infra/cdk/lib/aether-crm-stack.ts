import * as path from 'node:path';
import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as ecsPatterns from 'aws-cdk-lib/aws-ecs-patterns';
import * as ecrAssets from 'aws-cdk-lib/aws-ecr-assets';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as elbv2 from 'aws-cdk-lib/aws-elasticloadbalancingv2';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
import * as acm from 'aws-cdk-lib/aws-certificatemanager';

export class AetherCrmStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const certificateArn = process.env.ACM_CERTIFICATE_ARN;
    const cognitoDomainPrefix = process.env.COGNITO_DOMAIN_PREFIX;
    const publicBaseUrl = process.env.PUBLIC_BASE_URL?.replace(/\/$/, '');
    if (!certificateArn) {
      throw new Error('ACM_CERTIFICATE_ARN is required for the HTTPS company workspace.');
    }
    if (!cognitoDomainPrefix || !/^[a-z0-9-]{1,63}$/.test(cognitoDomainPrefix)) {
      throw new Error('Set COGNITO_DOMAIN_PREFIX to a unique lowercase Cognito domain prefix.');
    }
    let publicUrl: URL | undefined;
    try { if (publicBaseUrl) publicUrl = new URL(publicBaseUrl); } catch { /* reported below */ }
    if (!publicUrl || publicUrl.protocol !== 'https:' || publicUrl.username || publicUrl.password
        || publicUrl.pathname !== '/' || publicUrl.search || publicUrl.hash) {
      throw new Error('PUBLIC_BASE_URL must be the HTTPS URL employees will use for the workspace.');
    }
    const certificateRegion = certificateArn.split(':')[3];
    if (certificateRegion && !cdk.Token.isUnresolved(this.region) && certificateRegion !== this.region) {
      throw new Error('ACM_CERTIFICATE_ARN must be in the stack deployment region.');
    }

    const vpc = new ec2.Vpc(this, 'WorkspaceVpc', {
      maxAzs: 2,
      natGateways: 1,
    });
    const cluster = new ecs.Cluster(this, 'WorkspaceCluster', {
      vpc,
      containerInsightsV2: ecs.ContainerInsights.ENABLED,
    });
    const image = ecs.ContainerImage.fromDockerImageAsset(new ecrAssets.DockerImageAsset(this, 'PanmentisImage', {
      directory: path.join(__dirname, '../../..'),
      platform: ecrAssets.Platform.LINUX_ARM64,
    }));

    const databaseSecret = new secretsmanager.Secret(this, 'WorkspaceDatabaseSecret', {
      generateSecretString: {
        secretStringTemplate: JSON.stringify({ username: 'panmentis' }),
        generateStringKey: 'password',
        excludePunctuation: true,
      },
    });
    const database = new rds.DatabaseInstance(this, 'WorkspaceDatabase', {
      engine: rds.DatabaseInstanceEngine.postgres({ version: rds.PostgresEngineVersion.VER_16 }),
      credentials: rds.Credentials.fromSecret(databaseSecret),
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO),
      vpc,
      vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      databaseName: 'panmentis',
      allocatedStorage: 20,
      maxAllocatedStorage: 100,
      backupRetention: cdk.Duration.days(14),
      deletionProtection: true,
      publiclyAccessible: false,
      storageEncrypted: true,
      cloudwatchLogsExports: ['postgresql'],
      enablePerformanceInsights: true,
      autoMinorVersionUpgrade: true,
    });

    const userPool = new cognito.UserPool(this, 'WorkspaceUsers', {
      selfSignUpEnabled: false,
      signInAliases: { email: true },
      passwordPolicy: {
        minLength: 12,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
        requireSymbols: true,
      },
      mfa: cognito.Mfa.REQUIRED,
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });
    const client = userPool.addClient('WorkspaceWebClient', {
      oAuth: {
        flows: { authorizationCodeGrant: true },
        scopes: [cognito.OAuthScope.OPENID, cognito.OAuthScope.EMAIL, cognito.OAuthScope.PROFILE],
        callbackUrls: [publicBaseUrl + '/oauth2/idpresponse'],
        logoutUrls: [publicBaseUrl + '/'],
      },
      generateSecret: false,
      preventUserExistenceErrors: true,
      enableTokenRevocation: true,
      accessTokenValidity: cdk.Duration.minutes(15),
      idTokenValidity: cdk.Duration.minutes(15),
      refreshTokenValidity: cdk.Duration.days(1),
    });
    const userPoolDomain = userPool.addDomain('WorkspaceLoginDomain', {
      cognitoDomain: { domainPrefix: cognitoDomainPrefix },
    });

    const webTask = new ecs.FargateTaskDefinition(this, 'WebTask', {
      cpu: 512,
      memoryLimitMiB: 1024,
      runtimePlatform: { cpuArchitecture: ecs.CpuArchitecture.ARM64, operatingSystemFamily: ecs.OperatingSystemFamily.LINUX },
    });
    const workerTask = new ecs.FargateTaskDefinition(this, 'WorkerTask', {
      cpu: 512,
      memoryLimitMiB: 1024,
      runtimePlatform: { cpuArchitecture: ecs.CpuArchitecture.ARM64, operatingSystemFamily: ecs.OperatingSystemFamily.LINUX },
    });
    for (const task of [webTask, workerTask]) databaseSecret.grantRead(task.taskRole);

    const modelMode = process.env.BRAIN_MODEL_MODE || 'demo';
    const modelEnvironment: Record<string, string> = {
      AUTH_MODE: 'alb',
      BRAIN_DATABASE_HOST: database.dbInstanceEndpointAddress,
      BRAIN_DATABASE_NAME: 'panmentis',
      BRAIN_DATABASE_PORT: '5432',
      BRAIN_DATABASE_USER: 'panmentis',
      BRAIN_MODEL_MODE: modelMode,
      BRAIN_ALLOWED_TOOLS: process.env.BRAIN_ALLOWED_TOOLS ||
        (process.env.TWENTY_API_KEY_SECRET_ARN
          ? 'calculate,save_document,search_twenty_companies'
          : 'calculate,save_document'),
    };
    const appSecrets: Record<string, ecs.Secret> = {
      BRAIN_DATABASE_PASSWORD: ecs.Secret.fromSecretsManager(databaseSecret, 'password'),
    };
    if (process.env.TWENTY_API_KEY_SECRET_ARN) {
      if (!process.env.TWENTY_BASE_URL) {
        throw new Error('TWENTY_BASE_URL is required when TWENTY_API_KEY_SECRET_ARN is set.');
      }
      let twentyUrl: URL | undefined;
      try { twentyUrl = new URL(process.env.TWENTY_BASE_URL); } catch { /* reported below */ }
      if (!twentyUrl || twentyUrl.protocol !== 'https:' || twentyUrl.username || twentyUrl.password
          || twentyUrl.search || twentyUrl.hash) {
        throw new Error('TWENTY_BASE_URL must be a remote HTTPS origin or path prefix.');
      }
      modelEnvironment.TWENTY_BASE_URL = process.env.TWENTY_BASE_URL;
      appSecrets.TWENTY_API_KEY = ecs.Secret.fromSecretsManager(
        secretsmanager.Secret.fromSecretCompleteArn(this, 'TwentyApiKey', process.env.TWENTY_API_KEY_SECRET_ARN),
      );
    }
    if (process.env.NOTION_TOKEN_SECRET_ARN) {
      appSecrets.NOTION_TOKEN = ecs.Secret.fromSecretsManager(
        secretsmanager.Secret.fromSecretCompleteArn(this, 'NotionToken', process.env.NOTION_TOKEN_SECRET_ARN),
      );
    }
    const workerSecrets: Record<string, ecs.Secret> = { ...appSecrets };
    delete workerSecrets.NOTION_TOKEN;
    if (modelMode === 'bedrock') {
      for (const name of ['BEDROCK_MODEL_ID', 'BEDROCK_MODEL_ARN', 'BEDROCK_INPUT_USD_PER_MILLION', 'BEDROCK_OUTPUT_USD_PER_MILLION']) {
        if (!process.env[name]) throw new Error(`${name} is required when BRAIN_MODEL_MODE=bedrock.`);
        modelEnvironment[name] = process.env[name]!;
      }
      workerTask.addToTaskRolePolicy(new iam.PolicyStatement({
        actions: ['bedrock:InvokeModel', 'bedrock:InvokeModelWithResponseStream', 'bedrock:CountTokens'],
        resources: [modelEnvironment.BEDROCK_MODEL_ARN],
      }));
    } else if (modelMode === 'kimi_mcp') {
      const tokenArn = process.env.KIMI_MCP_TOKEN_SECRET_ARN;
      if (!tokenArn || !process.env.BRAIN_MCP_CALL_USD) {
        throw new Error('kimi_mcp requires KIMI_MCP_TOKEN_SECRET_ARN and a conservative BRAIN_MCP_CALL_USD reservation.');
      }
      if (!Number.isFinite(Number(process.env.BRAIN_MCP_CALL_USD)) || Number(process.env.BRAIN_MCP_CALL_USD) <= 0) {
        throw new Error('BRAIN_MCP_CALL_USD must be a positive numeric per-call reservation.');
      }
      modelEnvironment.BRAIN_MCP_CALL_USD = process.env.BRAIN_MCP_CALL_USD;
      modelEnvironment.KIMI_MCP_ENDPOINT = process.env.KIMI_MCP_ENDPOINT ||
        'https://ya6433qldlgu3zvhjqhh2cblyq0jdvpg.lambda-url.eu-west-1.on.aws/mcp';
      workerSecrets.KIMI_K3_MCP_TOKEN = ecs.Secret.fromSecretsManager(
        secretsmanager.Secret.fromSecretCompleteArn(this, 'KimiMCPToken', tokenArn),
      );
    } else if (modelMode !== 'demo') {
      throw new Error('BRAIN_MODEL_MODE must be demo, bedrock, or kimi_mcp.');
    }
    const webContainer = webTask.addContainer('Web', {
      image,
      logging: ecs.LogDrivers.awsLogs({ streamPrefix: 'panmentis-web' }),
      environment: modelEnvironment,
      secrets: appSecrets,
      healthCheck: {
        command: ['CMD-SHELL', 'python -c "import urllib.request; urllib.request.urlopen(\'http://127.0.0.1:5000/health/local\', timeout=3)"'],
        interval: cdk.Duration.seconds(30),
        timeout: cdk.Duration.seconds(5),
        retries: 3,
        startPeriod: cdk.Duration.seconds(45),
      },
    });
    webContainer.addPortMappings({ containerPort: 5000 });

    const workerContainer = workerTask.addContainer('Worker', {
      image,
      command: ['python', '-m', 'company_brain.worker'],
      logging: ecs.LogDrivers.awsLogs({ streamPrefix: 'panmentis-worker' }),
      environment: modelEnvironment,
      secrets: workerSecrets,
    });

    const web = new ecsPatterns.ApplicationLoadBalancedFargateService(this, 'WebService', {
      cluster,
      taskDefinition: webTask,
      desiredCount: 2,
      publicLoadBalancer: true,
      assignPublicIp: false,
      listenerPort: 443,
      redirectHTTP: true,
      circuitBreaker: { rollback: true },
      minHealthyPercent: 100,
      certificate: acm.Certificate.fromCertificateArn(this, 'WorkspaceCertificate', certificateArn),
    });
    web.targetGroup.configureHealthCheck({ path: '/health/local', healthyHttpCodes: '200' });
    const authenticatedRoutes = new elbv2.CfnListenerRule(this, 'RequireCognitoLogin', {
      listenerArn: web.listener.listenerArn,
      priority: 1,
      conditions: [{ field: 'path-pattern', pathPatternConfig: { values: ['/*'] } }],
      actions: [
        {
          type: 'authenticate-cognito',
          order: 1,
          authenticateCognitoConfig: {
            userPoolArn: userPool.userPoolArn,
            userPoolClientId: client.userPoolClientId,
            userPoolDomain: userPoolDomain.domainName,
            onUnauthenticatedRequest: 'authenticate',
            scope: 'openid email profile',
            sessionTimeout: 28800,
          },
        },
        { type: 'forward', order: 2, targetGroupArn: web.targetGroup.targetGroupArn },
      ],
    });
    authenticatedRoutes.node.addDependency(web.service);

    const worker = new ecs.FargateService(this, 'WorkerService', {
      cluster,
      taskDefinition: workerTask,
      desiredCount: 1,
      assignPublicIp: false,
      minHealthyPercent: 100,
      vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      circuitBreaker: { rollback: true },
    });
    database.connections.allowFrom(web.service, ec2.Port.tcp(5432), 'Authenticated web service to PostgreSQL');
    database.connections.allowFrom(worker, ec2.Port.tcp(5432), 'Background worker to PostgreSQL');

    new cdk.CfnOutput(this, 'UserPoolId', { value: userPool.userPoolId });
    new cdk.CfnOutput(this, 'UserPoolClientId', { value: client.userPoolClientId });
    new cdk.CfnOutput(this, 'CognitoLoginDomain', { value: userPoolDomain.baseUrl() });
    new cdk.CfnOutput(this, 'DatabaseEndpoint', { value: database.dbInstanceEndpointAddress });
    new cdk.CfnOutput(this, 'LoadBalancerDns', { value: web.loadBalancer.loadBalancerDnsName });
    new cdk.CfnOutput(this, 'WorkspaceUrl', { value: publicBaseUrl! });
    new cdk.CfnOutput(this, 'WorkerServiceName', { value: worker.serviceName });
  }
}

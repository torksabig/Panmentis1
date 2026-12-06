import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as ecsPatterns from 'aws-cdk-lib/aws-ecs-patterns';
import * as ecr from 'aws-cdk-lib/aws-ecr';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
import * as acm from 'aws-cdk-lib/aws-certificatemanager';

export class AetherCrmStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);
    const vpc = new ec2.Vpc(this, 'CrmVpc', { maxAzs: 2, natGateways: 1 });
    const cluster = new ecs.Cluster(this, 'CrmCluster', { vpc, containerInsights: true });
    const repository = new ecr.Repository(this, 'CrmRepository', { imageScanOnPush: true, lifecycleRules: [{ maxImageCount: 20 }] });
    const dbSecret = new secretsmanager.Secret(this, 'CrmDatabaseSecret', { generateSecretString: { secretStringTemplate: JSON.stringify({ username: 'crmapp' }), generateStringKey: 'password', excludePunctuation: true } });
    const database = new rds.DatabaseInstance(this, 'CrmDatabase', {
      engine: rds.DatabaseInstanceEngine.postgres({ version: rds.PostgresEngineVersion.VER_16 }),
      credentials: rds.Credentials.fromSecret(dbSecret),
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO),
      vpc, vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      databaseName: 'aethercrm', allocatedStorage: 20, maxAllocatedStorage: 100,
      backupRetention: cdk.Duration.days(7), deletionProtection: true, publiclyAccessible: false,
      storageEncrypted: true, cloudwatchLogsExports: ['postgresql'],
    });
    const userPool = new cognito.UserPool(this, 'CrmUsers', {
      selfSignUpEnabled: false, signInAliases: { email: true },
      passwordPolicy: { minLength: 12, requireLowercase: true, requireUppercase: true, requireDigits: true, requireSymbols: true },
      mfa: cognito.Mfa.REQUIRED, accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
    });
    const client = userPool.addClient('CrmWebClient', { authFlows: { userSrp: true }, generateSecret: false, preventUserExistenceErrors: true });
    const backupBucket = new s3.Bucket(this, 'CrmBackups', { blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL, encryption: s3.BucketEncryption.S3_MANAGED, versioned: true, enforceSSL: true, lifecycleRules: [{ expiration: cdk.Duration.days(90), noncurrentVersionExpiration: cdk.Duration.days(30) }] });
    const task = new ecs.FargateTaskDefinition(this, 'CrmTask', { cpu: 512, memoryLimitMiB: 1024 });
    dbSecret.grantRead(task.taskRole);
    const container = task.addContainer('Web', { image: ecs.ContainerImage.fromEcrRepository(repository, 'latest'), logging: ecs.LogDrivers.awsLogs({ streamPrefix: 'aether-crm' }), environment: { CRM_AUTH_MODE: 'cognito', BRAIN_MODEL_MODE: 'demo' }, secrets: { CRM_DATABASE_SECRET: ecs.Secret.fromSecretsManager(dbSecret) } });
    container.addPortMappings({ containerPort: 5000 });
    const certificateArn = process.env.ACM_CERTIFICATE_ARN;
    if (!certificateArn) {
      throw new Error('ACM_CERTIFICATE_ARN is required; do not deploy the public workspace over plain HTTP.');
    }
    const alb = new ecsPatterns.ApplicationLoadBalancedFargateService(this, 'CrmWeb', {
      cluster, taskDefinition: task, desiredCount: 2, publicLoadBalancer: true, assignPublicIp: false,
      listenerPort: 443,
      redirectHTTP: true,
      circuitBreaker: { rollback: true },
      minHealthyPercent: 100,
      certificate: acm.Certificate.fromCertificateArn(this, 'CrmCertificate', certificateArn),
    });
    alb.targetGroup.configureHealthCheck({ path: '/health/local', healthyHttpCodes: '200' });
    database.connections.allowFrom(alb.service, ec2.Port.tcp(5432), 'CRM service to RDS');
    new cdk.CfnOutput(this, 'RepositoryUri', { value: repository.repositoryUri });
    new cdk.CfnOutput(this, 'UserPoolId', { value: userPool.userPoolId });
    new cdk.CfnOutput(this, 'UserPoolClientId', { value: client.userPoolClientId });
    new cdk.CfnOutput(this, 'BackupBucket', { value: backupBucket.bucketName });
    new cdk.CfnOutput(this, 'LoadBalancerDns', { value: alb.loadBalancer.loadBalancerDnsName });
  }
}

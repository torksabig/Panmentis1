import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as ecsPatterns from 'aws-cdk-lib/aws-ecs-patterns';
import * as ecrAssets from 'aws-cdk-lib/aws-ecr-assets';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
import * as acm from 'aws-cdk-lib/aws-certificatemanager';
import * as wafv2 from 'aws-cdk-lib/aws-wafv2';
import * as backup from 'aws-cdk-lib/aws-backup';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as elbv2 from 'aws-cdk-lib/aws-elasticloadbalancingv2';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as sns from 'aws-cdk-lib/aws-sns';
import * as snsSubscriptions from 'aws-cdk-lib/aws-sns-subscriptions';
import * as cloudwatchActions from 'aws-cdk-lib/aws-cloudwatch-actions';
import * as path from 'node:path';

interface OssiStackProps extends cdk.StackProps {
  deploymentEnvironment: string;
}

export class OssiStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: OssiStackProps) {
    super(scope, id, props);

    const certificateArn = process.env.ACM_CERTIFICATE_ARN;
    const bootstrapSecretArn = process.env.OSSI_BOOTSTRAP_ADMIN_SECRET_ARN;
    const domainName = process.env.OSSI_DOMAIN_NAME;
    if (!certificateArn) throw new Error('ACM_CERTIFICATE_ARN is required. Ossi production must use HTTPS.');
    if (!bootstrapSecretArn) throw new Error('OSSI_BOOTSTRAP_ADMIN_SECRET_ARN must reference a Secrets Manager secret with email, password, and name JSON fields.');
    if (!domainName) throw new Error('OSSI_DOMAIN_NAME is required so the HTTPS URL matches the supplied ACM certificate.');
    const alarmEmail = process.env.OSSI_ALARM_EMAIL?.trim();
    if (props.deploymentEnvironment === 'production' && !alarmEmail) {
      throw new Error('OSSI_ALARM_EMAIL is required for production monitoring. Confirm the SNS subscription before launch.');
    }

    const vpc = new ec2.Vpc(this, 'OssiVpc', { maxAzs: 2, natGateways: 1 });
    const cluster = new ecs.Cluster(this, 'OssiCluster', { vpc, containerInsights: true });
    const dbSecret = new secretsmanager.Secret(this, 'OssiDatabaseSecret', {
      generateSecretString: { secretStringTemplate: JSON.stringify({ username: 'ossiapp' }), generateStringKey: 'password', excludePunctuation: true },
    });
    const database = new rds.DatabaseInstance(this, 'OssiDatabase', {
      engine: rds.DatabaseInstanceEngine.postgres({ version: rds.PostgresEngineVersion.VER_16 }),
      credentials: rds.Credentials.fromSecret(dbSecret),
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO),
      vpc, vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      databaseName: 'ossi', allocatedStorage: 20, maxAllocatedStorage: 100,
      backupRetention: cdk.Duration.days(7), deletionProtection: true, publiclyAccessible: false,
      storageEncrypted: true, cloudwatchLogsExports: ['postgresql'],
    });
    const alarmTopic = new sns.Topic(this, 'OssiAlarmTopic', {
      displayName: 'Ossi CRM operational alerts',
    });
    if (alarmEmail) alarmTopic.addSubscription(new snsSubscriptions.EmailSubscription(alarmEmail));
    const backupVault = new backup.BackupVault(this, 'OssiRdsBackupVault', { removalPolicy: cdk.RemovalPolicy.RETAIN });
    const backupPlan = backup.BackupPlan.daily35DayRetention(this, 'OssiRdsBackupPlan', backupVault);
    backupPlan.addSelection('OssiRdsSelection', {
      resources: [backup.BackupResource.fromRdsDatabaseInstance(database)],
      allowRestores: true,
    });
    const sessionSecret = new secretsmanager.Secret(this, 'OssiSessionSecret', {
      generateSecretString: { passwordLength: 64, excludePunctuation: true },
    });
    const logGroup = new logs.LogGroup(this, 'OssiApplicationLogs', {
      retention: logs.RetentionDays.THREE_MONTHS,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });
    const bootstrapSecret = secretsmanager.Secret.fromSecretCompleteArn(this, 'OssiBootstrapAdminSecret', bootstrapSecretArn);
    const task = new ecs.FargateTaskDefinition(this, 'OssiTask', { cpu: 512, memoryLimitMiB: 1024 });
    dbSecret.grantRead(task.taskRole);
    sessionSecret.grantRead(task.taskRole);
    bootstrapSecret.grantRead(task.taskRole);
    const container = task.addContainer('Web', {
      image: ecs.ContainerImage.fromAsset(path.resolve(__dirname, '../../..'), { platform: ecrAssets.Platform.LINUX_AMD64 }),
      logging: ecs.LogDrivers.awsLogs({ streamPrefix: 'ossi-crm', logGroup }),
      environment: {
        OSSI_AUTH_MODE: 'password', OSSI_ALLOW_REMOTE: 'true', OSSI_COOKIE_SECURE: 'true',
        OSSI_ORGANIZATION_ID: 'panmentis', OSSI_DB_HOST: database.dbInstanceEndpointAddress,
        OSSI_DB_PORT: database.dbInstanceEndpointPort, OSSI_DB_NAME: 'ossi', OSSI_DB_USER: 'ossiapp',
        OSSI_DB_SSLMODE: 'require', OSSI_SEED_DEMO_DATA: 'false', BRAIN_MODEL_MODE: 'demo',
      },
      secrets: {
        OSSI_DB_PASSWORD: ecs.Secret.fromSecretsManager(dbSecret, 'password'),
        OSSI_SESSION_SECRET: ecs.Secret.fromSecretsManager(sessionSecret),
        OSSI_BOOTSTRAP_ADMIN_EMAIL: ecs.Secret.fromSecretsManager(bootstrapSecret, 'email'),
        OSSI_BOOTSTRAP_ADMIN_PASSWORD: ecs.Secret.fromSecretsManager(bootstrapSecret, 'password'),
        OSSI_BOOTSTRAP_ADMIN_NAME: ecs.Secret.fromSecretsManager(bootstrapSecret, 'name'),
      },
    });
    container.addPortMappings({ containerPort: 5000 });
    const alb = new ecsPatterns.ApplicationLoadBalancedFargateService(this, 'OssiWeb', {
      cluster, taskDefinition: task, desiredCount: 2, publicLoadBalancer: true, assignPublicIp: false,
      listenerPort: 443, redirectHTTP: true,
      certificate: acm.Certificate.fromCertificateArn(this, 'CrmCertificate', certificateArn),
      circuitBreaker: { rollback: true }, minHealthyPercent: 100,
    });
    alb.targetGroup.configureHealthCheck({ path: '/health/ossi', healthyHttpCodes: '200' });
    database.connections.allowFrom(alb.service, ec2.Port.tcp(5432), 'Ossi service to RDS');

    const fiveMinutes = cdk.Duration.minutes(5);
    const serviceCpuAlarm = new cloudwatch.Alarm(this, 'OssiServiceCpuAlarm', {
      metric: alb.service.metricCpuUtilization({ period: fiveMinutes, statistic: 'Average' }),
      threshold: 80,
      evaluationPeriods: 3,
      datapointsToAlarm: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      alarmDescription: 'Ossi ECS CPU has stayed high. Review load and task capacity.',
    });
    serviceCpuAlarm.addAlarmAction(new cloudwatchActions.SnsAction(alarmTopic));
    const databaseCpuAlarm = new cloudwatch.Alarm(this, 'OssiDatabaseCpuAlarm', {
      metric: database.metricCPUUtilization({ period: fiveMinutes, statistic: 'Average' }),
      threshold: 80,
      evaluationPeriods: 3,
      datapointsToAlarm: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      alarmDescription: 'Ossi PostgreSQL CPU has stayed high. Review database load and sizing.',
    });
    databaseCpuAlarm.addAlarmAction(new cloudwatchActions.SnsAction(alarmTopic));
    const databaseStorageAlarm = new cloudwatch.Alarm(this, 'OssiDatabaseStorageAlarm', {
      metric: database.metricFreeStorageSpace({ period: fiveMinutes, statistic: 'Minimum' }),
      threshold: 5 * 1024 * 1024 * 1024,
      evaluationPeriods: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.LESS_THAN_THRESHOLD,
      alarmDescription: 'Ossi PostgreSQL free storage is below 5 GiB.',
    });
    databaseStorageAlarm.addAlarmAction(new cloudwatchActions.SnsAction(alarmTopic));
    const targetErrorAlarm = new cloudwatch.Alarm(this, 'OssiTargetErrorAlarm', {
      metric: alb.targetGroup.metrics.httpCodeTarget(elbv2.HttpCodeTarget.TARGET_5XX_COUNT, { period: fiveMinutes, statistic: 'Sum' }),
      threshold: 10,
      evaluationPeriods: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      alarmDescription: 'Ossi application returned repeated HTTP 5xx responses.',
    });
    targetErrorAlarm.addAlarmAction(new cloudwatchActions.SnsAction(alarmTopic));
    const unhealthyTargetAlarm = new cloudwatch.Alarm(this, 'OssiUnhealthyTargetAlarm', {
      metric: alb.targetGroup.metrics.unhealthyHostCount({ period: fiveMinutes, statistic: 'Maximum' }),
      threshold: 0,
      evaluationPeriods: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
      alarmDescription: 'Ossi has an unhealthy load balancer target.',
    });
    unhealthyTargetAlarm.addAlarmAction(new cloudwatchActions.SnsAction(alarmTopic));

    const webAcl = new wafv2.CfnWebACL(this, 'OssiWebAcl', {
      name: 'ossi-crm-rate-limit', scope: 'REGIONAL',
      defaultAction: { allow: {} },
      visibilityConfig: { cloudWatchMetricsEnabled: true, metricName: 'OssiOssiWebAcl', sampledRequestsEnabled: true },
      rules: [{
        name: 'LoginRateLimitByAddress', priority: 0,
        statement: {
          rateBasedStatement: {
            aggregateKeyType: 'IP', limit: 10,
            scopeDownStatement: {
              byteMatchStatement: {
                fieldToMatch: { uriPath: {} }, positionalConstraint: 'EXACTLY',
                searchString: '/api/ossi/v1/auth/login',
                textTransformations: [{ priority: 0, type: 'NONE' }],
              },
            },
          },
        },
        action: { block: {} },
        visibilityConfig: { cloudWatchMetricsEnabled: true, metricName: 'OssiCrmLoginRateLimit', sampledRequestsEnabled: true },
      }, {
        name: 'GeneralRateLimitByAddress', priority: 1,
        statement: { rateBasedStatement: { aggregateKeyType: 'IP', limit: 1000 } },
        action: { block: {} },
        visibilityConfig: { cloudWatchMetricsEnabled: true, metricName: 'OssiCrmGeneralRateLimit', sampledRequestsEnabled: true },
      }],
    });
    new wafv2.CfnWebACLAssociation(this, 'OssiWebAclAssociation', {
      resourceArn: alb.loadBalancer.loadBalancerArn, webAclArn: webAcl.attrArn,
    });

    new cdk.CfnOutput(this, 'DatabaseEndpoint', { value: database.dbInstanceEndpointAddress });
    new cdk.CfnOutput(this, 'DatabaseBackupVaultArn', { value: backupVault.backupVaultArn });
    new cdk.CfnOutput(this, 'AlarmTopicArn', { value: alarmTopic.topicArn });
    new cdk.CfnOutput(this, 'LoadBalancerDns', { value: alb.loadBalancer.loadBalancerDnsName });
    new cdk.CfnOutput(this, 'OssiUrl', { value: `https://${domainName}/app/ossi/home` });
  }
}

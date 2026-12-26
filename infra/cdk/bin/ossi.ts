#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { OssiStack } from '../lib/ossi-stack';

const app = new cdk.App();
const deploymentEnvironment = (process.env.OSSI_DEPLOY_ENV || 'production').trim().toLowerCase();
const supportedEnvironments = new Set(['production', 'staging', 'ci', 'development']);
if (!supportedEnvironments.has(deploymentEnvironment)) {
  throw new Error(`Unsupported OSSI_DEPLOY_ENV '${process.env.OSSI_DEPLOY_ENV}'. Use production, staging, ci, or development.`);
}
const stackId = deploymentEnvironment === 'production'
  ? 'OssiProduction'
  : `Ossi${deploymentEnvironment[0].toUpperCase()}${deploymentEnvironment.slice(1)}`;
new OssiStack(app, stackId, {
  deploymentEnvironment,
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: process.env.CDK_DEFAULT_REGION || 'eu-west-1' },
  terminationProtection: deploymentEnvironment === 'production',
});

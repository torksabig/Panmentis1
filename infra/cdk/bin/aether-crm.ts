#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { AetherCrmStack } from '../lib/aether-crm-stack';

const app = new cdk.App();
new AetherCrmStack(app, 'AetherCrmProduction', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: process.env.CDK_DEFAULT_REGION || 'eu-north-1' },
  terminationProtection: true,
});

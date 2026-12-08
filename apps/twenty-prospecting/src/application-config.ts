import { defineApplication } from 'twenty-sdk/define';

export const APPLICATION_UNIVERSAL_IDENTIFIER =
  'b455c53f-3014-495f-bae4-e11ee4d4769c';

export default defineApplication({
  universalIdentifier: APPLICATION_UNIVERSAL_IDENTIFIER,
  displayName: 'Panmentis Prospecting',
  description:
    'Research business prospects with source-backed contact details and update Twenty CRM records.',
  allowedOutboundHosts: [],
});

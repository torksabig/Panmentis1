import {
  createSearchParamsCodec,
  type SerializedSearchParams,
} from '@app/lib/split-router';
import { z } from 'zod';

/** Route-owned state used when another Ossi view opens a specific customer. */
export const ossiSalesSearch = {
  namespace: 'ossi-sales',
  schema: z.object({ customer: z.string() }),
  defaults: { customer: '' },
};

export const ossiSalesSearchCodec = createSearchParamsCodec(ossiSalesSearch);

export function ossiSalesSearchFor(
  customerId: string
): Record<string, SerializedSearchParams | undefined> {
  return {
    [ossiSalesSearch.namespace]: ossiSalesSearchCodec.serialize({
      customer: customerId,
    }),
  };
}

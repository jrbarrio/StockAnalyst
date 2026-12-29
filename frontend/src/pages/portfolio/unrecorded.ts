import type {Schemas} from '../../api/client';
import {localDate} from '../../format';

export function emptyForm() {
  return {
    symbol: '',
    type: 'buy' as Schemas['NewTransaction']['type'],
    date: localDate(new Date()),
    shares: '',
    price: '',
  };
}

/** What is entered in the form of a transaction and not recorded yet, for when the customer comes back from another page, or
 * after an outage. It is forgotten when the page is loaded, so it never passes to another customer. */
export const unrecorded: {form: ReturnType<typeof emptyForm> | null} = {form: null};

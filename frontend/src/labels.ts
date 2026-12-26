/** How the pages and the Copilot call the types that the API returns. */
import type {ExportFormat, Schemas} from './api/client';

export const TRANSACTION_TYPES: Record<Schemas['NewTransaction']['type'], string> = {
  buy: 'Buy',
  company_equity: 'Company equity',
  scrip: 'Scrip dividend',
  sell: 'Sell',
};

export const DIVIDEND_KINDS: Record<Schemas['DividendPayment']['kind'], string> = {
  cash: 'Cash',
  scrip: 'Scrip (shares)',
};

export const EXPORT_FORMATS: Record<ExportFormat, string> = {csv: 'CSV', xlsx: 'Excel', pdf: 'PDF'};

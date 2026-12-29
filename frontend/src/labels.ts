import type {ExportFormat} from './api/client';

/** Names that are the same in every language. */
export const EXPORT_FORMATS: Record<ExportFormat, string> = {csv: 'CSV', xlsx: 'Excel', pdf: 'PDF'};

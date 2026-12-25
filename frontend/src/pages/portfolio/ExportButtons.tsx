import {useMutation} from '@tanstack/react-query';
import {downloadPortfolio, type ExportFormat} from '../../api/client';
import {discardKeptData} from '../../api/queries';
import {Message} from '../../components/Message';

const FORMATS: Record<ExportFormat, string> = {csv: 'CSV', xlsx: 'Excel', pdf: 'PDF'};

/** Download the portfolio as a file. Without transactions there is only what went wrong, such as having none now. */
export function ExportButtons({empty}: {empty: boolean}) {
  const download = useMutation({
    mutationFn: downloadPortfolio,
    onError: () => void discardKeptData(), // it may have changed in another tab, such as to have nothing to export
  });
  const problem = download.isError && <Message kind="error">{download.error.message}</Message>;
  if (empty) return problem;
  return (
    <>
      <div className="file-actions" role="group" aria-label="Export">
        <span className="caption">Export</span>
        {Object.entries(FORMATS).map(([format, label]) => (
          <button
            key={format}
            type="button"
            className="button"
            disabled={download.isPending}
            onClick={() => download.mutate(format as ExportFormat)}
          >
            {label}
          </button>
        ))}
      </div>
      <p className="caption">
        The files have your financial data and aren't protected: keep them somewhere safe.
        {download.isPending && <span role="status"> Preparing the {FORMATS[download.variables]} file…</span>}
      </p>
      {problem}
    </>
  );
}

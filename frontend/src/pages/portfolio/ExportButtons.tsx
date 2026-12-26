import {useMutation} from '@tanstack/react-query';
import type {ExportFormat} from '../../api/client';
import {exportPortfolio} from '../../api/queries';
import {Message} from '../../components/Message';
import {EXPORT_FORMATS} from '../../labels';

/** Download the portfolio as a file. Without transactions there is only what went wrong, such as having none now. */
export function ExportButtons({empty}: {empty: boolean}) {
  const download = useMutation({mutationFn: (format: ExportFormat) => exportPortfolio(format)});
  const problem = download.isError && <Message kind="error">{download.error.message}</Message>;
  if (empty) return problem;
  return (
    <>
      <div className="file-actions" role="group" aria-label="Export">
        <span className="caption">Export</span>
        {Object.entries(EXPORT_FORMATS).map(([format, label]) => (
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
        {download.isPending && <span role="status"> Preparing the {EXPORT_FORMATS[download.variables]} file…</span>}
      </p>
      {problem}
    </>
  );
}

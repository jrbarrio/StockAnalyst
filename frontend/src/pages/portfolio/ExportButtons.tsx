import {useMutation} from '@tanstack/react-query';
import {type ExportFormat, textOf} from '../../api/client';
import {exportPortfolio} from '../../api/queries';
import {Message} from '../../components/Message';
import {EXPORT_FORMATS} from '../../labels';
import {t} from '../../texts';

/** Download the portfolio as a file. Without transactions there is only what went wrong, such as having none now. */
export function ExportButtons({empty}: {empty: boolean}) {
  const download = useMutation({mutationFn: (format: ExportFormat) => exportPortfolio(format)});
  const problem = download.isError && <Message kind="error">{textOf(download.error)(t())}</Message>;
  if (empty) return problem;
  return (
    <>
      <div className="file-actions" role="group" aria-label={t().exporting.title}>
        <span className="caption">{t().exporting.title}</span>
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
        {t().exporting.unprotected}
        {download.isPending && (
          <span role="status"> {t().exporting.preparing(EXPORT_FORMATS[download.variables])}</span>
        )}
      </p>
      {problem}
    </>
  );
}

import type {ReactNode} from 'react';
import {t} from '../texts';

interface Props {
  headers: ReactNode[];
  rows: ReactNode[][];
  height?: number; // the most it takes, in pixels; the rest is reached by scrolling
  className?: string;
}

/** A table of values. The first column names each row. */
export function DataTable({headers, rows, height = 500, className = ''}: Props) {
  return (
    // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- so that the keyboard scrolls it in every browser (ARC-09)
    <div className="table-area" style={{maxHeight: height}} tabIndex={0} role="group" aria-label={t().common.table}>
      <table className={`grid ${className}`}>
        <thead>
          <tr>
            {headers.map((header, index) => (
              <th key={index} scope="col">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {row.map((cell, column) => (
                <td key={column}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

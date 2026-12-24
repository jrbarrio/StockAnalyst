import type {ReactNode} from 'react';

interface Props {
  headers: ReactNode[];
  rows: ReactNode[][];
  height?: number;  // the most it takes, in pixels; the rest is reached by scrolling
  className?: string;
}

/** A table of values. The first column names each row. */
export function DataTable({headers, rows, height = 500, className = ''}: Props) {
  return (
    <div className="table-area" style={{maxHeight: height}} tabIndex={0} role="group" aria-label="Table">
      <table className={`grid ${className}`}>
        <thead><tr>{headers.map((header, index) => <th key={index} scope="col">{header}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{cell}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}

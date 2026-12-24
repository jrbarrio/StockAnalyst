import type {ReactNode} from 'react';
import {Help} from './Help';
import {Icon} from './Icon';

interface Figure {
  label: string;
  value: ReactNode;
  delta?: string | null;
  plain?: boolean; // the delta is a note, neither good nor bad
  help?: ReactNode;
}

export function Metric({label, value, delta, plain = false, help}: Figure) {
  const falls = delta?.startsWith('-');
  return (
    <div className="metric">
      <div className="metric-label">
        <span>{label}</span>
        {help && <Help>{help}</Help>}
      </div>
      <div className="metric-value">{value}</div>
      {delta && (
        <div className={`metric-delta ${plain ? 'plain' : falls ? 'down' : 'up'}`}>
          <Icon name={falls ? 'down' : 'up'} />
          {delta}
        </div>
      )}
    </div>
  );
}

export function Metrics({columns = 2, children}: {columns?: number; children: ReactNode}) {
  return (
    <div className="metrics" style={{'--columns': columns} as React.CSSProperties}>
      {children}
    </div>
  );
}

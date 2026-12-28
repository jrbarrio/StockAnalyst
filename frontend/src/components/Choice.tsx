import {type ReactNode, useId} from 'react';
import {Help} from './Help';

interface Props<T extends string> {
  label: string;
  options: readonly T[];
  names: Record<T, string>;
  value: T;
  onChange: (option: T) => void;
  help?: ReactNode;
}

/** One of a few options, all in view. */
export function Choice<T extends string>({label, options, names, value, onChange, help}: Props<T>) {
  const name = useId();
  return (
    <div className="field">
      <div className="field-label">
        <span>{label}</span>
        {help && <Help>{help}</Help>}
      </div>
      <div className="choice" role="radiogroup" aria-label={label}>
        {options.map(option => (
          <label key={option}>
            <input type="radio" name={name} checked={option === value} onChange={() => onChange(option)} />
            <span>{names[option]}</span>
          </label>
        ))}
      </div>
    </div>
  );
}

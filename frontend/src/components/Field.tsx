import {type ReactNode, useId} from 'react';
import {Help} from './Help';

interface Props {
  label: string;
  help?: ReactNode;
  children: (id: string) => ReactNode; // the control, which has to have that id
}

export function Field({label, help, children}: Props) {
  const id = useId();
  return (
    <div className="field">
      <div className="field-label">
        <label htmlFor={id}>{label}</label>
        {help && <Help>{help}</Help>}
      </div>
      {children(id)}
    </div>
  );
}

import {type ReactNode, useState} from 'react';

/** A collapsible section. What is inside is drawn when it is opened. */
export function Section({
  title,
  className = 'section',
  children,
}: {
  title: string;
  className?: string;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details className={className} open={open} onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>{title}</summary>
      {open && <div className="section-content">{children}</div>}
    </details>
  );
}

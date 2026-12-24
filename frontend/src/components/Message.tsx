import type {ReactNode} from 'react';

type Kind = 'info' | 'success' | 'warning' | 'error';

/** A box with a message. In a text, a blank line separates paragraphs and `commands` go between backticks. */
export function Message({kind = 'info', children}: {kind?: Kind; children: ReactNode}) {
  const paragraphs = typeof children === 'string' ? children.split('\n\n') : [children];
  return (
    <div className={`message ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      {paragraphs.map((paragraph, index) => (
        <p key={index}>{withCommands(paragraph)}</p>
      ))}
    </div>
  );
}

function withCommands(content: ReactNode) {
  if (typeof content !== 'string') return content;
  return content.split('`').map((part, index) => (index % 2 ? <code key={index}>{part}</code> : part));
}

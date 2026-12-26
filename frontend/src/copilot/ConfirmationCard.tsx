import {Message} from '../components/Message';
import type {ProposalEntry} from './conversation';

interface Props {
  entry: ProposalEntry;
  onConfirm: () => void;
  onCancel: () => void;
}

/** A change that the Copilot wants to make. Only its Confirm button makes it. */
export function ConfirmationCard({entry: {proposal, state, problem, remark}, onConfirm, onCancel}: Props) {
  const {title, details, note} = proposal;
  return (
    <div className="card stack confirmation" role="group" aria-label={title}>
      <h3>{title}</h3>
      <dl>
        {details.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {note && <p className="caption">{note}</p>}
      {(state === 'waiting' || state === 'sending') && (
        <div className="actions">
          <button type="button" className="button primary" disabled={state === 'sending'} onClick={onConfirm}>
            Confirm
          </button>
          <button type="button" className="button" disabled={state === 'sending'} onClick={onCancel}>
            Cancel
          </button>
        </div>
      )}
      {state === 'sending' && <p className="caption">Sending…</p>}
      {state === 'done' && <p className="green">✓ Done</p>}
      {remark && <Message kind="warning">{remark}</Message>}
      {state === 'cancelled' && <p className="caption">Cancelled. Nothing was changed.</p>}
      {state === 'failed' && <Message kind="error">{problem}</Message>}
    </div>
  );
}

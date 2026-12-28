import {Message} from '../components/Message';
import type {ProposalEntry} from './conversation';
import {t} from '../texts';

interface Props {
  entry: ProposalEntry;
  onConfirm: () => void;
  onCancel: () => void;
}

/** Something that the Copilot wants to do. Only its first button does it. */
export function ConfirmationCard({entry: {proposal, state, settling, problem, remark}, onConfirm, onCancel}: Props) {
  const {details, note} = proposal;
  const title = proposal.title(t());
  const words = proposal.changesData ? t().copilot.change : t().copilot.download;
  const disabled = settling || state === 'sending';
  return (
    <div className="card stack confirmation" role="group" aria-label={title}>
      <h3>{title}</h3>
      <dl>
        {details(t()).map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {note && <p className="caption">{note(t())}</p>}
      {problem && <Message kind="error">{problem(t())}</Message>}
      {(state === 'waiting' || state === 'sending') && (
        <div className="actions">
          <button type="button" className="button primary" disabled={disabled} onClick={onConfirm}>
            {words.confirm}
          </button>
          <button type="button" className="button" disabled={disabled} onClick={onCancel}>
            {t().common.cancel}
          </button>
        </div>
      )}
      {state === 'sending' && <p className="caption">{words.sending}</p>}
      {state === 'done' && <p className="green">✓ {words.done}</p>}
      {remark && <Message kind="warning">{remark(t())}</Message>}
      {state === 'cancelled' && <p className="caption">{words.cancelled}</p>}
    </div>
  );
}

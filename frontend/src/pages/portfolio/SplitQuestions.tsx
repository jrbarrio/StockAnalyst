import type {Schemas} from '../../api/client';
import {general} from '../../format';

export type Split = Schemas['Transaction'];
type Purchase = NonNullable<Split['looks_recorded_by']>;

export interface SplitChoice {
  split: Split;
  counted: boolean;
  purchase?: Purchase; // that of the question answered
}

const MOST_SHOWN = 3;

interface Props {
  transactions: Split[];
  disabled: boolean;
  onChoose: (choice: SplitChoice) => void;
}

/** Asks about each split whose shares the customer may have recorded too: only they know, and until they say so both count. */
export function SplitQuestions({transactions, disabled, onChoose}: Props) {
  const asked = transactions.filter(({looks_recorded_by: purchase}) => purchase);
  const left = asked.length - MOST_SHOWN;
  return (
    <>
      {asked.slice(0, MOST_SHOWN).map(split => (
        <Question
          key={`${split.symbol} ${split.date}`}
          split={split}
          purchase={split.looks_recorded_by!}
          disabled={disabled}
          onChoose={onChoose}
        />
      ))}
      {left > 0 && (
        <p className="caption">{`And ${left} more question${left > 1 ? 's' : ''} like ${left > 1 ? 'these' : 'this'}.`}</p>
      )}
    </>
  );
}

function Question({
  split,
  purchase,
  disabled,
  onChoose,
}: {split: Split; purchase: Purchase} & Omit<Props, 'transactions'>) {
  const {symbol, date, shares} = split;
  const kind = purchase.type === 'buy' ? 'a purchase' : 'a scrip dividend';
  return (
    <div className="card split-question" role="group" aria-label={`Split of ${symbol}, ${date}`}>
      <h4>Are these the same shares?</h4>
      <p>
        {`The split of ${symbol} on ${date} already added ${general(shares)} shares, and you recorded ${kind} of ` +
          `${general(purchase.shares)} on ${purchase.date}. If they are the same, they count twice.`}
      </p>
      <div className="actions">
        <button
          type="button"
          className="button"
          disabled={disabled}
          onClick={() => onChoose({split, purchase, counted: false})}
        >
          Same shares: don't count the split
        </button>
        <button
          type="button"
          className="button"
          disabled={disabled}
          onClick={() => onChoose({split, purchase, counted: true})}
        >
          Different: count both
        </button>
      </div>
    </div>
  );
}

/** What a choice did. */
export function chosen({symbol, date, counted, shares}: Schemas['ChosenSplit'], {split, purchase}: SplitChoice) {
  const name = `The split of ${symbol} on ${date}`;
  if (counted) {
    return split.counted
      ? `${name} and the shares that you recorded both count, as before.`
      : `${name} counts again: it adds ${general(shares)} shares.`;
  }
  const paid = purchase?.type === 'buy' && purchase.price > 0;
  return [
    `${name} no longer counts: ${general(shares)} shares fewer.`,
    paid &&
      `Those that you recorded on ${purchase.date} count at the price you recorded. If they were free, change their type to ` +
        'Scrip dividend.',
  ]
    .filter(Boolean)
    .join(' ');
}

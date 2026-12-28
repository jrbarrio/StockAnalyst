import type {Schemas} from '../../api/client';
import {general} from '../../format';
import {t} from '../../texts';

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
      {left > 0 && <p className="caption">{t().splits.more(left)}</p>}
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
  const texts = t().splits;
  return (
    <div className="card split-question" role="group" aria-label={texts.label(symbol, date)}>
      <h4>{texts.title}</h4>
      <p>{texts.question[purchase.type](symbol, date, general(shares), general(purchase.shares), purchase.date)}</p>
      <div className="actions">
        <button
          type="button"
          className="button"
          disabled={disabled}
          onClick={() => onChoose({split, purchase, counted: false})}
        >
          {texts.same}
        </button>
        <button
          type="button"
          className="button"
          disabled={disabled}
          onClick={() => onChoose({split, purchase, counted: true})}
        >
          {texts.different}
        </button>
      </div>
    </div>
  );
}

/** What a choice did. */
export function chosen({symbol, date, counted, shares}: Schemas['ChosenSplit'], {split, purchase}: SplitChoice) {
  const texts = t().splits;
  if (counted) {
    return split.counted ? texts.bothCount(symbol, date) : texts.countsAgain(symbol, date, general(shares));
  }
  const paid = purchase?.type === 'buy' && purchase.price > 0;
  return [texts.noLonger(symbol, date, general(shares)), paid && texts.atPrice(purchase.date)]
    .filter(Boolean)
    .join(' ');
}

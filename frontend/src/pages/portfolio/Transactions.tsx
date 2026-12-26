import {useQuery} from '@tanstack/react-query';
import {useEffect, useRef} from 'react';
import {request, type Schemas} from '../../api/client';
import {transactionsQuery, useChange} from '../../api/queries';
import {Help} from '../../components/Help';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {general, NOTHING, number, signedGeneral, splitRatio} from '../../format';
import {TRANSACTION_TYPES} from '../../labels';
import {ChangeType} from './ChangeType';
import {ExportButtons} from './ExportButtons';
import {ImportButton, ImportPanel} from './ImportPanel';
import {chosen, type SplitChoice, SplitQuestions} from './SplitQuestions';
import {TransactionForm} from './TransactionForm';

type Transaction = Schemas['Transaction'];
type RecordedType = Schemas['NewTransaction']['type'];

/** Record purchases and sales, and the history of all of them. */
export function Transactions() {
  return (
    <>
      <p className="caption">
        Record your purchases and sales; your holdings, average cost, gains and dividends are calculated from them.
      </p>
      <TransactionForm />
      <Loaded query={useQuery(transactionsQuery)}>{transactions => <History transactions={transactions} />}</Loaded>
    </>
  );
}

function History({transactions}: {transactions: Transaction[]}) {
  const remove = useChange((id: number) =>
    request('delete', '/api/transactions/{transaction_id}', {path: {transaction_id: id}}),
  );
  const changeType = useChange(({id, type}: {id: number; type: RecordedType}) =>
    request('put', '/api/transactions/{transaction_id}/type', {path: {transaction_id: id}, body: {type}}),
  );
  const chooseSplit = useChange(({split: {symbol, date}, counted, purchase}: SplitChoice) =>
    request('put', '/api/transactions/splits/{symbol}/{split_date}', {
      path: {symbol, split_date: date},
      body: {counted, purchase_id: purchase?.id ?? null},
    }),
  );
  const changes = [remove, changeType, chooseSplit];
  const failed = changes.find(({error}) => error)?.error;
  const disabled = changes.some(({isPending}) => isPending);
  const result = useRef<HTMLDivElement>(null);
  const focusIsDue = useRef(false);
  const forgetLast = () => changes.forEach(change => change.reset()); // only what the last one did is told
  const actions = {
    disabled,
    remove: (id: number) => {
      forgetLast();
      remove.mutate(id);
    },
    changeType: (id: number, type: RecordedType) => {
      forgetLast();
      changeType.mutate({id, type});
    },
    chooseSplit: (choice: SplitChoice) => {
      forgetLast();
      focusIsDue.current = true;
      chooseSplit.mutate(choice);
    },
  };

  useEffect(() => {
    if (!focusIsDue.current || !(chooseSplit.isSuccess || chooseSplit.isError)) return;
    focusIsDue.current = false;
    const {split, purchase} = chooseSplit.variables;
    // Its question goes, or being disabled took the focus from the button. Anywhere else, the customer moved it.
    if (!document.activeElement?.matches('body, :disabled, .split-question *')) return;
    // The row can be far below the question, and what happened wouldn't be seen.
    (purchase ? result.current : document.getElementById(splitButton(split)))?.focus();
  }); // in any render: a quick answer leaves none in between with the buttons disabled

  return (
    <>
      <SplitQuestions transactions={transactions} disabled={disabled} onChoose={actions.chooseSplit} />
      <div className="history-title">
        <h4>Transaction history ({transactions.length})</h4>
        <ExportButtons empty={!transactions.length} />
        <ImportButton />
      </div>
      <ImportPanel />
      {failed && (
        <div ref={result} tabIndex={-1}>
          <Message kind="error">{failed.message}</Message>
        </div>
      )}
      {changeType.isSuccess && <Message kind="success">{changed(changeType.data)}</Message>}
      {chooseSplit.isSuccess && (
        <div ref={result} tabIndex={-1}>
          <Message kind="success">{chosen(chooseSplit.data, chooseSplit.variables)}</Message>
        </div>
      )}
      {transactions.length ? (
        <HistoryTable transactions={transactions} actions={actions} />
      ) : (
        <p>No transactions yet.</p>
      )}
    </>
  );
}

const splitButton = ({symbol, date}: Transaction) => `split-${symbol}-${date}`;

function changed({
  symbol,
  type,
  date,
  shares,
  marked_as_cash: cash,
  recognized_for: scrip,
}: Schemas['ChangedTransaction']) {
  return [
    `Changed ${general(shares)} ${symbol} of ${date} to ${TRANSACTION_TYPES[type]}.`,
    cash && `Its dividend of ${cash} is now marked as Cash.`,
    scrip &&
      `It is shown as Scrip because it counts as the shares of the dividend of ${scrip}. If you received that one in ` +
        'cash, choose Cash for it in the Dividend history.',
  ]
    .filter(Boolean)
    .join(' ');
}

interface TableProps {
  transactions: Transaction[];
  actions: {
    disabled: boolean;
    remove: (id: number) => void;
    changeType: (id: number, type: RecordedType) => void;
    chooseSplit: (choice: SplitChoice) => void;
  };
}

function HistoryTable({transactions, actions}: TableProps) {
  return (
    <>
      <div className="wide-table">
        <table className="list">
          <thead>
            <tr>
              {['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Amount', ''].map(name => (
                <th key={name} scope="col">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {transactions.map(transaction => {
              const {id, date, symbol, type, recorded_type: recorded, shares, price, amount} = transaction;
              return (
                <tr key={id ?? `${symbol} ${date}`}>
                  <td>{date}</td>
                  <td>
                    <strong>{symbol}</strong>
                  </td>
                  <td>
                    <Type transaction={transaction} />
                  </td>
                  <td>{type !== 'split' ? general(shares) : transaction.counted ? signedGeneral(shares) : NOTHING}</td>
                  <td>{number(price, 4)}</td>
                  <td>{amount === null ? NOTHING : number(amount)}</td>
                  <td>
                    {id !== null && recorded !== null && (
                      <div className="row-actions">
                        <ChangeType
                          transaction={`${general(shares)} ${symbol}, ${date}`}
                          recorded={recorded}
                          disabled={actions.disabled}
                          onChange={type => actions.changeType(id, type)}
                        />
                        <button
                          type="button"
                          className="button"
                          disabled={actions.disabled}
                          onClick={() => actions.remove(id)}
                        >
                          Delete
                        </button>
                      </div>
                    )}
                    {type === 'split' && (shares > 0 || !transaction.counted) && (
                      <button
                        id={splitButton(transaction)}
                        type="button"
                        className="button"
                        aria-label={`${transaction.counted ? "Don't count" : 'Count'} the split of ${symbol}, ${date}`}
                        disabled={actions.disabled}
                        onClick={() => actions.chooseSplit({split: transaction, counted: !transaction.counted})}
                      >
                        {transaction.counted ? "Don't count" : 'Count'}
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="caption">
        Prices and amounts are in each ticker's currency, as recorded. <strong>Scrip</strong>: shares received as a
        scrip dividend, recorded with the Scrip dividend type, or the purchase of the same stock worth closest to a
        dividend, around its ex-dividend date, if that dividend is marked as scrip in the Dividend history of My
        portfolio (change it there to Cash to make it a normal purchase). They count as free shares: their amount is not
        money invested and adds no cost. Change type corrects how a transaction was recorded, with the price it has; to
        correct anything else, delete it and record it again. <strong>Company equity</strong>: shares bought through a
        company equity plan; they count as a normal purchase at the price recorded. <strong>Split</strong>: shares a
        stock split added to (or a reverse split removed from) the shares you held the day before, rounded down to whole
        shares; they come from the split itself, cost nothing and can't be deleted. Don't count leaves out those of a
        split, if you recorded the same shares yourself or didn't receive them.
      </p>
    </>
  );
}

const TYPES = {
  buy: {label: 'Buy', color: 'green'},
  sell: {label: 'Sell', color: 'red'},
  company_equity: {label: 'Company equity', color: 'blue', help: 'Shares bought through a company equity plan'},
  scrip: {label: 'Scrip', color: 'violet', help: 'Shares received as a scrip dividend'},
  split: {label: 'Split', color: 'orange'},
} satisfies Record<Transaction['type'], {label: string; color: string; help?: string}>;

const RECOGNIZED =
  'Recorded as Buy, but it counts as the shares of a scrip dividend: it is the purchase worth closest to a dividend ' +
  'that is marked as scrip in the Dividend history. If you received that dividend in cash, choose Cash for it there.';

function Type({transaction}: {transaction: Transaction}) {
  const {type, recorded_type: recorded, shares, split_ratio: ratio, shares_left_out: leftOut} = transaction;
  const {label, color, help}: {label: string; color: string; help?: string} = TYPES[type];
  const explanation =
    type === 'scrip' && recorded === 'buy'
      ? RECOGNIZED
      : ratio === null
        ? help
        : leftOut !== null
          ? `Stock split ${splitRatio(ratio)}. You chose not to count it: it would add ${general(leftOut)} shares`
          : `Stock split ${splitRatio(ratio)}: shares ${shares > 0 ? 'added' : 'removed'} at no cost`;
  return (
    <span className={`with-help ${color}`}>
      {label}
      {leftOut !== null && ', not counted'}
      {explanation && <Help>{explanation}</Help>}
    </span>
  );
}

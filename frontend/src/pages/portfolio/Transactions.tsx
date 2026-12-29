import {useQuery} from '@tanstack/react-query';
import {useEffect, useRef} from 'react';
import {request, type Schemas, textOf} from '../../api/client';
import {transactionsQuery, useChange} from '../../api/queries';
import {Help} from '../../components/Help';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {general, NOTHING, number, signedGeneral, splitRatio} from '../../format';
import {ChangeType} from './ChangeType';
import {ExportButtons} from './ExportButtons';
import {ImportButton, ImportPanel} from './ImportPanel';
import {chosen, type SplitChoice, SplitQuestions} from './SplitQuestions';
import {TransactionForm} from './TransactionForm';
import {Rich} from '../../components/Rich';
import {t} from '../../texts';

type Transaction = Schemas['Transaction'];
type RecordedType = Schemas['NewTransaction']['type'];

/** Record purchases and sales, and the history of all of them. */
export function Transactions() {
  return (
    <>
      <p className="caption">{t().form.introduction}</p>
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
        <h4>{t().history.title(transactions.length)}</h4>
        <ExportButtons empty={!transactions.length} />
        <ImportButton />
      </div>
      <ImportPanel />
      {failed && (
        <div ref={result} tabIndex={-1}>
          <Message kind="error">{textOf(failed)(t())}</Message>
        </div>
      )}
      {changeType.isSuccess && <Message kind="success">{changed(changeType.data)}</Message>}
      {chooseSplit.isSuccess && (
        <div ref={result} tabIndex={-1}>
          <Message kind="success">{chosen(chooseSplit.data, chooseSplit.variables)}</Message>
        </div>
      )}
      {transactions.length ? <HistoryTable transactions={transactions} actions={actions} /> : <p>{t().history.none}</p>}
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
  const texts = t().history;
  return [
    texts.changed(general(shares), symbol, date, t().transactionTypes[type]),
    cash && texts.markedAsCash(cash),
    scrip && texts.recognized(scrip),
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
  const {words, history: texts} = t();
  return (
    <>
      <div className="wide-table">
        <table className="list">
          <thead>
            <tr>
              {[words.date, words.ticker, words.type, words.shares, words.price, words.amount, ''].map(name => (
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
                          {texts.delete}
                        </button>
                      </div>
                    )}
                    {type === 'split' && (shares > 0 || !transaction.counted) && (
                      <button
                        id={splitButton(transaction)}
                        type="button"
                        className="button"
                        aria-label={(transaction.counted ? texts.dontCountSplit : texts.countSplit)(symbol, date)}
                        disabled={actions.disabled}
                        onClick={() => actions.chooseSplit({split: transaction, counted: !transaction.counted})}
                      >
                        {transaction.counted ? texts.dontCount : texts.count}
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
        <Rich>{texts.about}</Rich>
      </p>
    </>
  );
}

const COLORS: Record<Transaction['type'], string> = {
  buy: 'green',
  sell: 'red',
  company_equity: 'blue',
  scrip: 'violet',
  split: 'orange',
};

function Type({transaction}: {transaction: Transaction}) {
  const {type, shares_left_out: leftOut} = transaction;
  const explanation = explained(transaction);
  return (
    <span className={`with-help ${COLORS[type]}`}>
      {t().history.types[type]}
      {leftOut !== null && t().history.notCounted}
      {explanation && <Help>{explanation}</Help>}
    </span>
  );
}

function explained({type, recorded_type: recorded, shares, split_ratio: ratio, shares_left_out: leftOut}: Transaction) {
  const texts = t().history;
  if (type === 'scrip') return recorded === 'buy' ? texts.recognizedHelp : texts.scripHelp;
  if (type === 'company_equity') return texts.companyEquityHelp;
  if (ratio === null) return undefined;
  if (leftOut !== null) return texts.leftOutHelp(splitRatio(ratio), general(leftOut));
  return (shares > 0 ? texts.addedHelp : texts.removedHelp)(splitRatio(ratio));
}

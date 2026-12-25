import {useQuery} from '@tanstack/react-query';
import {request, type Schemas} from '../../api/client';
import {transactionsQuery, useChange} from '../../api/queries';
import {Help} from '../../components/Help';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {general, NOTHING, number, signedGeneral, splitRatio} from '../../format';
import {ExportButtons} from './ExportButtons';
import {ImportButton, ImportPanel} from './ImportPanel';
import {TransactionForm} from './TransactionForm';

type Transaction = Schemas['Transaction'];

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
  return (
    <>
      <div className="history-title">
        <h4>Transaction history ({transactions.length})</h4>
        <ExportButtons empty={!transactions.length} />
        <ImportButton />
      </div>
      <ImportPanel />
      {remove.isError && <Message kind="error">{remove.error.message}</Message>}
      {transactions.length ? <HistoryTable transactions={transactions} remove={remove} /> : <p>No transactions yet.</p>}
    </>
  );
}

interface TableProps {
  transactions: Transaction[];
  remove: {mutate: (id: number) => void; isPending: boolean};
}

function HistoryTable({transactions, remove}: TableProps) {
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
              const {id, date, symbol, type, shares, price, amount} = transaction;
              return (
                <tr key={id ?? `${symbol} ${date}`}>
                  <td>{date}</td>
                  <td>
                    <strong>{symbol}</strong>
                  </td>
                  <td>
                    <Type transaction={transaction} />
                  </td>
                  <td>{type === 'split' ? signedGeneral(shares) : general(shares)}</td>
                  <td>{number(price, 4)}</td>
                  <td>{amount === null ? NOTHING : number(amount)}</td>
                  <td>
                    {id !== null && (
                      <button
                        type="button"
                        className="button"
                        disabled={remove.isPending}
                        onClick={() => remove.mutate(id)}
                      >
                        Delete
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
        money invested and adds no cost. To correct a transaction, delete it and record it again.{' '}
        <strong>Company equity</strong>: shares bought through a company equity plan; they count as a normal purchase at
        the price recorded. <strong>Split</strong>: shares a stock split added to (or a reverse split removed from) the
        shares you held the day before, rounded down to whole shares; they come from the split itself, cost nothing and
        can't be deleted.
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

function Type({transaction: {type, shares, split_ratio: ratio}}: {transaction: Transaction}) {
  const {label, color, help}: {label: string; color: string; help?: string} = TYPES[type];
  const explanation =
    ratio === null ? help : `Stock split ${splitRatio(ratio)}: shares ${shares > 0 ? 'added' : 'removed'} at no cost`;
  return (
    <span className={`with-help ${color}`}>
      {label}
      {explanation && <Help>{explanation}</Help>}
    </span>
  );
}

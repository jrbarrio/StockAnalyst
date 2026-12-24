import {useState} from 'react';
import {request, type Schemas} from '../../api/client';
import {useChange} from '../../api/queries';
import {DataTable} from '../../components/DataTable';
import {Field} from '../../components/Field';
import {Help} from '../../components/Help';
import {Message} from '../../components/Message';
import {general, number} from '../../format';

type Payment = Schemas['DividendPayment'];
const KINDS: Record<Payment['kind'], string> = {cash: 'Cash', scrip: 'Scrip (shares)'};

/** The dividends earned, one row per payment, with a choice of how each was received. */
export function DividendHistory({dividends}: {dividends: Schemas['Dividends']}) {
  const {payments, totals, base_currency: currency} = dividends;
  const [chosen, setChosen] = useState('');
  const received = totals.find(({symbol}) => symbol === (chosen || null)) ?? totals[0]!;
  const shown = payments.filter(({symbol}) => received.symbol === null || symbol === received.symbol);
  const change = useChange(({symbol, ex_date, kind}: Payment) =>
    request('put', '/api/dividends/{symbol}/{ex_date}', {path: {symbol, ex_date}, body: {kind}}),
  );
  const names = new Map(payments.map(({symbol, name}) => [symbol, name]));
  return (
    <>
      <h2>Dividend history</h2>
      <Field label="Ticker">
        {id => (
          <select id={id} value={received.symbol ?? ''} onChange={event => setChosen(event.target.value)}>
            <option value="">All tickers</option>
            {totals.map(
              ({symbol}) => symbol && <option key={symbol} value={symbol}>{`${symbol} · ${names.get(symbol)}`}</option>,
            )}
          </select>
        )}
      </Field>
      {change.isError && <Message kind="error">{change.error.message}</Message>}
      <DataTable
        className="payments"
        headers={[
          'Ex-dividend date',
          'Ticker',
          'Shares',
          <PerShare />,
          `Amount (${currency})`,
          <span className="with-help">
            Received as<Help>In cash, or as new shares instead of cash (scrip dividend)</Help>
          </span>,
        ]}
        rows={shown.map(payment => [
          payment.ex_date,
          payment.symbol,
          general(payment.shares),
          number(payment.per_share, 4),
          number(payment.amount),
          <ReceivedAs
            payment={payment}
            disabled={change.isPending}
            onChange={kind => change.mutate({...payment, kind})}
          />,
        ])}
      />
      <p className="caption">
        {`${received.payments} payments: ${number(received.cash)} ${currency} collected in cash; ${number(received.scrip)} ` +
          `${currency} taken as scrip shares. Cash dividends count as dividends collected; scrip dividends count as the shares ` +
          `you received. ${received.suggested} of the scrip ones are suggested because a small purchase of the same stock ` +
          '(worth about the dividend) was recorded around the ex-dividend date; check them. You can change how any payment was ' +
          'received, except those recorded as a Scrip dividend transaction.'}
      </p>
    </>
  );
}

export function PerShare() {
  return (
    <span className="with-help">
      Per share<Help>In the ticker's currency</Help>
    </span>
  );
}

interface ReceivedAsProps {
  payment: Payment;
  disabled: boolean;
  onChange: (kind: Payment['kind']) => void;
}

function ReceivedAs({payment: {symbol, ex_date: date, kind, recorded}, disabled, onChange}: ReceivedAsProps) {
  return (
    <span className="with-help">
      <select
        aria-label={`${symbol} dividend of ${date} received as`}
        value={kind}
        disabled={disabled || recorded}
        onChange={event => onChange(event.target.value as Payment['kind'])}
      >
        {Object.entries(KINDS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      {recorded && (
        <Help>
          Scrip dividends recorded as transactions stay scrip: delete the Scrip dividend transaction in Transactions to
          receive them in cash.
        </Help>
      )}
    </span>
  );
}

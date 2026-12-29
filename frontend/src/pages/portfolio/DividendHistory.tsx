import {useState} from 'react';
import {request, type Schemas, textOf} from '../../api/client';
import {useChange} from '../../api/queries';
import {DataTable} from '../../components/DataTable';
import {Field} from '../../components/Field';
import {Help} from '../../components/Help';
import {Message} from '../../components/Message';
import {general, money, number} from '../../format';
import {t} from '../../texts';

type Payment = Schemas['DividendPayment'];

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
      <h2>{t().dividends.history}</h2>
      <Field label={t().words.ticker}>
        {id => (
          <select id={id} value={received.symbol ?? ''} onChange={event => setChosen(event.target.value)}>
            <option value="">{t().dividends.allTickers}</option>
            {totals.map(
              ({symbol}) => symbol && <option key={symbol} value={symbol}>{`${symbol} · ${names.get(symbol)}`}</option>,
            )}
          </select>
        )}
      </Field>
      {change.isError && <Message kind="error">{textOf(change.error)(t())}</Message>}
      <DataTable
        className="payments"
        headers={[
          t().words.exDividendDate,
          t().words.ticker,
          t().words.shares,
          <PerShare />,
          t().words.amountIn(currency),
          <span className="with-help">
            {t().words.receivedAs}
            <Help>{t().dividends.receivedAsHelp}</Help>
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
        {t().dividends.totals(
          received.payments,
          money(received.cash, currency),
          money(received.scrip, currency),
          received.suggested,
        )}
      </p>
    </>
  );
}

export function PerShare() {
  return (
    <span className="with-help">
      {t().words.perShare}
      <Help>{t().dividends.perShareHelp}</Help>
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
        aria-label={t().dividends.receivedAs(symbol, date)}
        value={kind}
        disabled={disabled || recorded}
        onChange={event => onChange(event.target.value as Payment['kind'])}
      >
        {Object.entries(t().dividendKinds).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      {recorded && <Help>{t().dividends.recorded}</Help>}
    </span>
  );
}

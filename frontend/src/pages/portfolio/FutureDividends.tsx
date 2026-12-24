import {keepPreviousData, useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {projectionQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {projectionFigure} from '../../charts/portfolio';
import {Choice} from '../../components/Choice';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {Section} from '../../components/Section';
import {day, general, money, monthAndYear, number, percent} from '../../format';
import {useRemembered} from '../../remembered';
import {PerShare} from './DividendHistory';

type Projection = Schemas['ProjectedDividends'];
const GROUPS = {Month: 'month', Year: 'year'} as const;
type Group = keyof typeof GROUPS;

/** Dividends expected on the current holdings until December of next year. */
export function FutureDividends() {
  const [group, setGroup] = useRemembered<Group>('projection group', 'Month');
  const query = useQuery({...projectionQuery(GROUPS[group]), placeholderData: keepPreviousData});
  return (
    <>
      <h2>Future dividends</h2>
      <Choice label="Group by" options={Object.keys(GROUPS) as Group[]} value={group} onChange={setGroup} />
      <Loaded query={query}>
        {projection =>
          projection ? (
            <Expected projection={projection} />
          ) : (
            <Message>None of your current holdings paid dividends in the last 12 months.</Message>
          )
        }
      </Loaded>
    </>
  );
}

function Expected({projection}: {projection: Projection}) {
  const {base_currency: currency, end, next_payment: next, payments} = projection;
  const figure = useMemo(() => projectionFigure(projection), [projection]);
  return (
    <>
      <Metrics columns={4}>
        <Metric
          label={`Expected to ${monthAndYear(end)}`}
          value={money(projection.total, currency)}
          help={`From today to the end of ${end.slice(0, 4)}, the last projected year`}
        />
        <Metric label="Next 12 months" value={money(projection.next_12_months, currency)} />
        <Metric
          label="Forward yield"
          value={percent(projection.forward_yield)}
          help="Next 12 months of expected dividends relative to the current value"
        />
        <Metric
          label="Next payment"
          value={money(next.amount, currency)}
          help={`${next.symbol}, ex-dividend around ${day(next.ex_date)}`}
        />
      </Metrics>
      <Chart {...figure} />
      <Section title={`Expected payments (${payments.length})`}>
        <DataTable
          headers={['Ex-dividend date (approx.)', 'Ticker', 'Shares', <PerShare />, `Amount (${currency})`]}
          rows={payments.map(({ex_date: date, symbol, shares, per_share: perShare, amount}) => [
            date,
            symbol,
            general(shares),
            number(perShare, 4),
            number(amount),
          ])}
        />
      </Section>
      <p className="caption">
        Projection from today to December of next year: each company repeats the dividends per share it paid over the
        last 12 months, on the same dates, on the shares you hold today and at today's exchange rates. Gross amounts,
        whether they end up paid in cash or as scrip shares. Dividend changes, special dividends and new purchases are
        not foreseen.
      </p>
    </>
  );
}

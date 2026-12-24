import {useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {tickerDividendsQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {paymentsFigure, yearlyFigure} from '../../charts/ticker';
import {Choice} from '../../components/Choice';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {Section} from '../../components/Section';
import {general, NOTHING, number, percent, percentage} from '../../format';
import {useRemembered} from '../../remembered';

type Data = Schemas['TickerDividends'];

/** Up to 2 years each payment is a bar; longer, one bar per year. */
const RANGES = {'1Y': 1, '2Y': 2, '5Y': 5, '10Y': 10, '20Y': 20, Max: Infinity};
type Range = keyof typeof RANGES;

export function Dividends({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(tickerDividendsQuery(symbol))}>
      {data => (
        <>
          {data.payments.length ? <History data={data} /> : <Message>No dividend history.</Message>}
          <h2>Splits</h2>
          {data.splits.length ? (
            <DataTable headers={['Date', 'Ratio']} rows={newestFirst(data.splits, value => general(value))} />
          ) : (
            <p>No splits recorded.</p>
          )}
        </>
      )}
    </Loaded>
  );
}

function newestFirst(values: Schemas['DatedValue'][], format: (value: number) => string) {
  return values.map(({date, value}) => [date, format(value)]).reverse();
}

function History({data}: {data: Data}) {
  const last = data.payments.at(-1)!;
  return (
    <>
      <DividendChart data={data} />
      <Metrics columns={5}>
        <Metric label="Last dividend" value={number(last.value, 4)} help={last.date} />
        <Metric label="Annual rate" value={number(data.annual_rate, 4)} />
        <Metric label="5y avg yield" value={percentage(data.five_year_avg_yield_pct)} />
        <Metric label="Payout ratio" value={percent(data.payout_ratio)} />
        <Metric label="Ex-dividend date" value={data.ex_dividend_date ?? NOTHING} />
      </Metrics>
      <NextDividend upcoming={data.next_dividend} />
      <Section title="All dividend payments">
        <DataTable headers={['Date', 'Dividend']} rows={newestFirst(data.payments, value => number(value, 4))} />
      </Section>
    </>
  );
}

function DividendChart({data}: {data: Data}) {
  const [range, setRange] = useRemembered<Range>('dividend range', '5Y');
  const years = RANGES[range];
  const shown = years === 1 ? data.last_year : data.last_two_years;
  const figure = useMemo(
    () =>
      years <= 2
        ? paymentsFigure(shown, range)
        : yearlyFigure(
            data.per_year.filter(({year}) => year > data.this_year - years),
            data.this_year,
          ),
    [data, range, shown, years],
  );
  return (
    <>
      <Choice label="Range" options={Object.keys(RANGES) as Range[]} value={range} onChange={setRange} />
      {years <= 2 && !shown.length ? (
        <Message>{`No dividends in the last ${years} year${years > 1 ? 's' : ''}.`}</Message>
      ) : (
        <Chart {...figure} />
      )}
    </>
  );
}

function NextDividend({upcoming}: {upcoming: Schemas['NextDividend'] | null}) {
  const note = !upcoming
    ? 'None expected: no dividend announced and none paid in the last 12 months.'
    : upcoming.estimated
      ? "Estimated: last year's dividend on the same date a year later, not announced yet."
      : 'Announced by the company (Yahoo Finance).';
  return (
    <Metrics columns={5}>
      <Metric
        label={upcoming?.estimated ? 'Next dividend (estimated)' : 'Next dividend'}
        value={number(upcoming?.per_share, 4)}
        help={note}
      />
      <Metric
        label="Next ex-dividend date"
        value={upcoming?.ex_date ?? NOTHING}
        help={`${note} Buy before this date to earn the dividend.`}
      />
      <Metric
        label="Payment date"
        value={upcoming?.pay_date ?? NOTHING}
        help={upcoming?.pay_date ? note : 'Not announced yet.'}
      />
    </Metrics>
  );
}

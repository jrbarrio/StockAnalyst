import {useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {inLanguage, useLanguage} from '../../language';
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
import {t} from '../../texts';

type Data = Schemas['TickerDividends'];

/** Up to 2 years each payment is a bar; longer, one bar per year. */
const RANGES = {'1y': 1, '2y': 2, '5y': 5, '10y': 10, '20y': 20, max: Infinity};
type Range = keyof typeof RANGES;

export function Dividends({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(tickerDividendsQuery(symbol))}>
      {data => (
        <>
          {data.payments.length ? <History data={data} /> : <Message>{t().tickerDividends.none}</Message>}
          <h2>{t().tickerDividends.splits}</h2>
          {data.splits.length ? (
            <DataTable
              headers={[t().words.date, t().tickerDividends.ratio]}
              rows={newestFirst(data.splits, value => general(value))}
            />
          ) : (
            <p>{t().tickerDividends.noSplits}</p>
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
  const texts = t().tickerDividends;
  return (
    <>
      <DividendChart data={data} />
      <Metrics columns={5}>
        <Metric label={texts.last} value={number(last.value, 4)} help={last.date} />
        <Metric label={texts.annualRate} value={number(data.annual_rate, 4)} />
        <Metric label={texts.averageYield} value={percentage(data.five_year_avg_yield_pct)} />
        <Metric label={texts.payout} value={percent(data.payout_ratio)} />
        <Metric label={t().words.exDividendDate} value={data.ex_dividend_date ?? NOTHING} />
      </Metrics>
      <NextDividend upcoming={data.next_dividend} />
      <Section title={texts.all}>
        <DataTable
          headers={[t().words.date, texts.dividend]}
          rows={newestFirst(data.payments, value => number(value, 4))}
        />
      </Section>
    </>
  );
}

function DividendChart({data}: {data: Data}) {
  const [range, setRange] = useRemembered<Range>('dividend range', '5y');
  const years = RANGES[range];
  const shown = years === 1 ? data.last_year : data.last_two_years;
  const language = useLanguage();
  const figure = useMemo(
    () =>
      inLanguage(language, () =>
        years <= 2
          ? paymentsFigure(shown, t().ranges[range])
          : yearlyFigure(
              data.per_year.filter(({year}) => year > data.this_year - years),
              data.this_year,
            ),
      ),
    [language, data, range, shown, years],
  );
  return (
    <>
      <Choice
        label={t().tickerDividends.range}
        options={Object.keys(RANGES) as Range[]}
        names={t().ranges}
        value={range}
        onChange={setRange}
      />
      {years <= 2 && !shown.length ? <Message>{t().tickerDividends.noneIn(years)}</Message> : <Chart {...figure} />}
    </>
  );
}

function NextDividend({upcoming}: {upcoming: Schemas['NextDividend'] | null}) {
  const texts = t().tickerDividends;
  const note = !upcoming ? texts.noneExpected : upcoming.estimated ? texts.estimated : texts.announced;
  return (
    <Metrics columns={5}>
      <Metric
        label={upcoming?.estimated ? texts.nextEstimated : texts.next}
        value={number(upcoming?.per_share, 4)}
        help={note}
      />
      <Metric label={texts.nextExDate} value={upcoming?.ex_date ?? NOTHING} help={texts.nextExDateHelp(note)} />
      <Metric
        label={texts.paymentDate}
        value={upcoming?.pay_date ?? NOTHING}
        help={upcoming?.pay_date ? note : texts.notAnnounced}
      />
    </Metrics>
  );
}

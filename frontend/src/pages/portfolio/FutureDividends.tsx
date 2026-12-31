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
import {inLanguage, useLanguage} from '../../language';
import {t} from '../../texts';

type Projection = Schemas['ProjectedDividends'];
type Group = Projection['group_by'];
const GROUPS: Group[] = ['month', 'year'];

/** Dividends expected on the current holdings until December of next year. */
export function FutureDividends() {
  const [group, setGroup] = useRemembered<Group>('projection group', 'month');
  const query = useQuery({...projectionQuery(group), placeholderData: keepPreviousData});
  return (
    <>
      <h2>{t().futureDividends.title}</h2>
      <Choice
        label={t().futureDividends.groupBy}
        options={GROUPS}
        names={t().futureDividends.groups}
        value={group}
        onChange={setGroup}
      />
      <Loaded query={query}>
        {projection =>
          projection ? <Expected projection={projection} /> : <Message>{t().futureDividends.none}</Message>
        }
      </Loaded>
    </>
  );
}

function Expected({projection}: {projection: Projection}) {
  const {base_currency: currency, end, next_payment: next, payments} = projection;
  const language = useLanguage();
  const figure = useMemo(() => inLanguage(language, () => projectionFigure(projection)), [language, projection]);
  const texts = t().futureDividends;
  return (
    <>
      <Metrics columns={4}>
        <Metric
          label={texts.expectedTo(monthAndYear(end))}
          value={money(projection.total, currency)}
          help={texts.expectedToHelp(end.slice(0, 4))}
        />
        <Metric label={texts.nextYear} value={money(projection.next_12_months, currency)} />
        <Metric label={texts.forwardYield} value={percent(projection.forward_yield)} help={texts.forwardYieldHelp} />
        <Metric
          label={texts.next}
          value={money(next.amount, currency)}
          help={texts.nextHelp(next.symbol, day(next.ex_date))}
        />
      </Metrics>
      <Chart {...figure} />
      <Section title={texts.payments(payments.length)}>
        <DataTable
          headers={[
            texts.approximateDate,
            t().words.ticker,
            t().words.shares,
            <PerShare />,
            t().words.amountIn(currency),
          ]}
          rows={payments.map(({ex_date: date, symbol, shares, per_share: perShare, amount}) => [
            date,
            symbol,
            general(shares),
            number(perShare, 4),
            number(amount),
          ])}
        />
      </Section>
      <p className="caption">{texts.about}</p>
    </>
  );
}

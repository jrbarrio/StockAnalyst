import {keepPreviousData, useQuery} from '@tanstack/react-query';
import type {Schemas} from '../../api/client';
import {portfolioQuery} from '../../api/queries';
import {InTopBar} from '../../components/Layout';
import {Loaded} from '../../components/Loaded';
import type {Period} from '../../components/periods';
import {Tabs} from '../../components/Tabs';
import {day, money} from '../../format';
import {useRemembered} from '../../remembered';
import {Dividends} from './Dividends';
import {ExportMenu} from './ExportMenu';
import {SideFigures} from './SideFigures';
import {Transactions} from './Transactions';
import {Value} from './Value';
import {t, type Texts} from '../../texts';

export function Portfolio() {
  const [tab, setTab] = useRemembered<keyof Texts['portfolio']['tabs']>('portfolio tab', 'value');
  const [period, setPeriod] = useRemembered<Period>('portfolio period', '1y');
  const query = useQuery({...portfolioQuery(period), placeholderData: keepPreviousData});
  const portfolio = query.isSuccess ? query.data : null;
  return (
    <div className="stack">
      <InTopBar>
        <ExportMenu empty={query.isSuccess && query.data === null} />
      </InTopBar>
      <h1>{t().pages.portfolio}</h1>
      {portfolio && <ValueLine portfolio={portfolio} />}
      {portfolio && <SideFigures portfolio={portfolio} />}
      <Tabs
        active={tab}
        onChange={setTab}
        titles={t().portfolio.tabs}
        tabs={{
          value: () => <Value query={query} period={period} onPeriodChange={setPeriod} />,
          transactions: () => <Transactions />,
          dividends: () => <Loaded query={query}>{valued => <Dividends hasTransactions={valued !== null} />}</Loaded>,
        }}
      />
    </div>
  );
}

/** The value, in the main area too because a phone starts with the sidebar closed, and its date. */
function ValueLine({portfolio}: {portfolio: Schemas['Portfolio']}) {
  const {figures, base_currency: currency, as_of: asOf, waiting_for: waiting} = portfolio;
  return (
    <p className="caption">
      <strong>{money(figures.value, currency)}</strong>
      {asOf && ` · ${t().portfolio.asOf(day(asOf))}`}
      {waiting.length > 0 && ` ${t().portfolio.waitingFor(waiting.join(', '))}`}
    </p>
  );
}

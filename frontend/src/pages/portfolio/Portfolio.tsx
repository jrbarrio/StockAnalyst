import {keepPreviousData, useQuery} from '@tanstack/react-query';
import type {Schemas} from '../../api/client';
import {portfolioQuery} from '../../api/queries';
import {Loaded} from '../../components/Loaded';
import {type PeriodLabel, PERIODS} from '../../components/periods';
import {Tabs} from '../../components/Tabs';
import {day, money} from '../../format';
import {useRemembered} from '../../remembered';
import {Dividends} from './Dividends';
import {SideFigures} from './SideFigures';
import {Transactions} from './Transactions';
import {Value} from './Value';

export function Portfolio() {
  const [tab, setTab] = useRemembered('portfolio tab', 'Value');
  const [period, setPeriod] = useRemembered<PeriodLabel>('portfolio period', '1Y');
  const query = useQuery({...portfolioQuery(PERIODS[period]), placeholderData: keepPreviousData});
  const portfolio = query.isSuccess ? query.data : null;
  return (
    <div className="stack">
      <h1>My portfolio</h1>
      {portfolio && <ValueLine portfolio={portfolio} />}
      {portfolio && <SideFigures portfolio={portfolio} />}
      <Tabs
        active={tab}
        onChange={setTab}
        tabs={{
          Value: () => <Value query={query} period={period} onPeriodChange={setPeriod} />,
          Transactions: () => <Transactions />,
          Dividends: () => <Loaded query={query}>{valued => <Dividends hasTransactions={valued !== null} />}</Loaded>,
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
      {asOf && ` · Values as of ${day(asOf)}, the latest date with prices for all your stocks`}
      {waiting.length > 0 && ` (newer prices are waiting for ${waiting.join(', ')})`}
    </p>
  );
}

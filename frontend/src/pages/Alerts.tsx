import {useQuery} from '@tanstack/react-query';
import {useNavigate, useSearchParams} from 'react-router';
import type {Schemas} from '../api/client';
import {alertsQuery} from '../api/queries';
import {AlertsGrid} from '../components/AlertsGrid';
import {InSidebar} from '../components/Layout';
import {Loaded} from '../components/Loaded';
import {Message} from '../components/Message';
import {Metric, Metrics} from '../components/Metric';
import {Screen, Verdict} from '../components/Screen';
import {tickerAddress} from '../addresses';

type Alert = Schemas['Alert'];

export function Alerts() {
  const query = useQuery(alertsQuery);
  return (
    <div className="stack">
      <h1>Alerts</h1>
      <p className="caption">
        Your tickers, owned and under observation, placed by the entry criteria they meet: the best matches are at the
        top right. A mechanical check of your criteria, not investment advice.
      </p>
      <Loaded query={query} waiting="Checking your tickers…">
        {({alerts, totals}) =>
          alerts.length ? (
            <>
              <Totals totals={totals} minTiming={alerts[0]!.screen.min_timing} />
              <Checked alerts={alerts} minTiming={alerts[0]!.screen.min_timing} />
            </>
          ) : (
            <Message>No tickers to check yet. Add some to your observation list in My tickers.</Message>
          )
        }
      </Loaded>
    </div>
  );
}

function Totals({totals, minTiming}: {totals: Schemas['AlertTotals']; minTiming: number}) {
  return (
    <InSidebar>
      <hr />
      <div className="main-figure">
        <Metric label="All criteria met" value={totals.all_met} />
      </div>
      <Metrics>
        <Metric
          label="Entry signal"
          value={totals.entry_signals}
          help={`At least ${minTiming} timing signals met, whatever the fundamentals`}
        />
        <Metric label="Tickers checked" value={totals.checked} />
      </Metrics>
    </InSidebar>
  );
}

function Checked({alerts, minTiming}: {alerts: Alert[]; minTiming: number}) {
  const [parameters, setParameters] = useSearchParams();
  const selected = alerts.find(alert => alert.symbol === parameters.get('symbol')) ?? alerts[0]!;
  const select = (symbol: string) => setParameters({symbol}, {replace: true});
  return (
    <div className="alerts">
      <div className="stack">
        <AlertsGrid alerts={alerts} selected={selected.symbol} onSelect={select} />
        <h3>{selected.name ? `${selected.symbol}, ${selected.name}` : selected.symbol}</h3>
        <Screen screen={selected.screen} />
      </div>
      <Ranking alerts={alerts} selected={selected.symbol} onSelect={select} minTiming={minTiming} />
    </div>
  );
}

interface RankingProps {
  alerts: Alert[];
  selected: string;
  onSelect: (symbol: string) => void;
  minTiming: number;
}

function Ranking({alerts, selected, onSelect, minTiming}: RankingProps) {
  const navigate = useNavigate();
  return (
    <div className="stack">
      <h3>Ranking</h3>
      {alerts.map((alert, index) => {
        const {symbol, name, owned, entry_signal: entry, screen} = alert,
          isSelected = symbol === selected;
        const notes = [owned && 'owned', isSelected && 'selected']
          .filter(Boolean)
          .map(note => ` · ${note}`)
          .join('');
        return (
          <div key={symbol} className={entry ? 'alert-row entry' : 'alert-row'}>
            <span className="muted">{index + 1}</span>
            <div>
              <button
                type="button"
                className={isSelected ? 'button primary' : 'button plain'}
                title={name ?? undefined}
                onClick={() => onSelect(symbol)}
              >
                <strong>{symbol}</strong>
                {notes}
              </button>
              <div>
                <Verdict verdict={screen.verdict} />
              </div>
              <div className="counts caption">
                {`${screen.timing_met}/${screen.timing} timing, ${screen.fundamentals_met}/${screen.fundamentals} fundamentals`}
              </div>
            </div>
            <button type="button" className="button" onClick={() => navigate(tickerAddress(symbol))}>
              Open
            </button>
          </div>
        );
      })}
      <p className="caption">
        All criteria met first, then by timing signals, then by fundamentals. Framed tickers have an entry signal: at
        least {minTiming} timing signals, whatever the fundamentals.
      </p>
    </div>
  );
}

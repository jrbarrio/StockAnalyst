import type {Schemas} from '../api/client';

type Alert = Schemas['Alert'];
interface Props {
  alerts: Alert[];
  selected: string;
  onSelect: (symbol: string) => void;
}

/** The tickers placed by the criteria they meet: timing signals across, fundamentals upwards. */
export function AlertsGrid({alerts, selected, onSelect}: Props) {
  const {timing, fundamentals, min_timing: minTiming} = alerts[0]!.screen;
  const across = levels(timing),
    upwards = levels(fundamentals).reverse();

  function kind(timingMet: number, fundamentalsMet: number) {
    if (timingMet < minTiming) return 'cell';
    return fundamentalsMet === fundamentals ? 'cell all' : 'cell signal';
  }

  return (
    <div className="alerts-grid">
      <p>Fundamentals met</p>
      <div
        className="cells"
        style={{
          gridTemplateColumns: `auto repeat(${across.length}, minmax(0, 1fr))`,
          gridTemplateRows: `repeat(${upwards.length}, minmax(84px, auto)) auto`,
        }}
      >
        {upwards.map(fundamentalsMet => [
          <span key={fundamentalsMet} className="level">
            {fundamentalsMet}
          </span>,
          ...across.map(timingMet => (
            <div
              key={`${fundamentalsMet}-${timingMet}`}
              className={kind(timingMet, fundamentalsMet)}
              data-timing={timingMet}
              data-fundamentals={fundamentalsMet}
            >
              {alerts
                .filter(({screen}) => screen.timing_met === timingMet && screen.fundamentals_met === fundamentalsMet)
                .map(alert => (
                  <Ticker key={alert.symbol} alert={alert} selected={alert.symbol === selected} onSelect={onSelect} />
                ))}
            </div>
          )),
        ])}
        <span />
        {across.map(timingMet => (
          <span key={timingMet} className="level">
            {timingMet}
          </span>
        ))}
      </div>
      <p className="across">Timing signals met</p>
      <p className="legend">
        <span>
          <i className="all" />
          All criteria met
        </span>
        <span>
          <i className="entry" />
          Entry signal
        </span>
      </p>
    </div>
  );
}

function levels(most: number) {
  return Array.from({length: most + 1}, (_, level) => level);
}

function Ticker({alert, selected, onSelect}: {alert: Alert; selected: boolean; onSelect: (symbol: string) => void}) {
  const {symbol, screen, entry_signal: entry} = alert,
    name = alert.name ?? symbol;
  return (
    <button
      type="button"
      className={entry ? 'ticker entry' : 'ticker'}
      title={name}
      aria-pressed={selected}
      aria-label={
        `${symbol}: ${name}, ${screen.timing_met} timing signals and ${screen.fundamentals_met} fundamentals met` +
        (entry ? ', entry signal' : '')
      }
      onClick={() => onSelect(symbol)}
    >
      {symbol}
    </button>
  );
}

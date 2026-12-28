import type {Schemas} from '../../api/client';
import {Change} from '../../components/Change';
import {general, money, NOTHING, number, percent} from '../../format';
import {t} from '../../texts';

interface Props {
  holdings: Schemas['Holding'][];
  currency: string;
  period: string;
  onOpen: (symbol: string) => void;
}

export function HoldingsTable({holdings, currency, period, onOpen}: Props) {
  const texts = t().holdings;
  const headers = [
    t().words.ticker,
    t().words.shares,
    texts.averageCost,
    t().words.price,
    texts.cost(currency),
    texts.value(currency),
    texts.weight,
    texts.dividends(currency),
    texts.scripShares,
    t().words.gain,
    texts.day,
    period,
    '',
  ];
  return (
    <div className="wide-table">
      <table className="list">
        <thead>
          <tr>
            {headers.map(header => (
              <th key={header} scope="col">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {holdings.map(h => (
            <tr key={h.symbol}>
              <td>
                <strong>{h.symbol}</strong>
                <div className="muted">{h.name || NOTHING}</div>
              </td>
              <td>{general(h.shares)}</td>
              <td>{money(h.avg_cost, h.currency)}</td>
              <td>{money(h.price, h.currency)}</td>
              <td>{number(h.cost)}</td>
              <td>{number(h.value)}</td>
              <td>{percent(h.weight, 1)}</td>
              <td>{h.dividends ? number(h.dividends) : NOTHING}</td>
              <td>{h.scrip_shares ? general(h.scrip_shares) : NOTHING}</td>
              <td>
                <Change rate={h.total_return} />
              </td>
              <td>
                <Change rate={h.day_return} />
              </td>
              <td>
                <Change rate={h.period_return} />
              </td>
              <td>
                <button type="button" className="button" onClick={() => onOpen(h.symbol)}>
                  {t().common.open}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

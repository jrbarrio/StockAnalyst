import {useQuery} from '@tanstack/react-query';
import {holdersQuery} from '../../api/queries';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {general, NOTHING, number} from '../../format';
import {t} from '../../texts';

export function Holders({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(holdersQuery(symbol))}>
      {({major, institutional}) => (
        <div className="holders">
          <div className="stack">
            <h2>{t().holders.major}</h2>
            {major.length ? (
              <DataTable
                headers={[t().holders.breakdown, t().words.value]}
                rows={major.map(({name, value}) => [name, fraction(value)])}
              />
            ) : (
              <p>{t().common.notAvailable}</p>
            )}
          </div>
          <div className="stack">
            <h2>{t().holders.institutional}</h2>
            {institutional.length ? (
              <DataTable
                headers={[
                  t().holders.holder,
                  t().holders.reported,
                  t().holders.held,
                  t().words.shares,
                  t().words.value,
                  t().holders.change,
                ]}
                rows={institutional.map(
                  ({holder, date_reported: reported, pct_held: held, shares, value, pct_change: change}) => [
                    holder,
                    reported ?? NOTHING,
                    fraction(held),
                    number(shares, 0),
                    number(value, 0),
                    fraction(change),
                  ],
                )}
              />
            ) : (
              <p>{t().common.notAvailable}</p>
            )}
          </div>
        </div>
      )}
    </Loaded>
  );
}

function fraction(value: number | null) {
  return value === null ? NOTHING : general(value, 4);
}

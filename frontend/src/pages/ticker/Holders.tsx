import {useQuery} from '@tanstack/react-query';
import {holdersQuery} from '../../api/queries';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {general, NOTHING, number} from '../../format';

export function Holders({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(holdersQuery(symbol))}>
      {({major, institutional}) => (
        <div className="holders">
          <div className="stack">
            <h2>Major holders</h2>
            {major.length ? (
              <DataTable
                headers={['Breakdown', 'Value']}
                rows={major.map(({name, value}) => [name, fraction(value)])}
              />
            ) : (
              <p>Not available.</p>
            )}
          </div>
          <div className="stack">
            <h2>Top institutional holders</h2>
            {institutional.length ? (
              <DataTable
                headers={['Holder', 'Date reported', '% held', 'Shares', 'Value', '% change']}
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
              <p>Not available.</p>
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

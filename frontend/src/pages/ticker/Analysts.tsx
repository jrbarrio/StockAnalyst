import {useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {analystsQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {ratingsFigure} from '../../charts/ticker';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {NOTHING, number, signedPercent, title} from '../../format';

export function Analysts({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(analystsQuery(symbol))}>
      {({consensus, opinions, targets, trends}) => (
        <>
          <Metrics columns={5}>
            <Metric label="Consensus" value={consensus ? title(consensus) : NOTHING} />
            <Metric label="Analysts" value={opinions || NOTHING} />
            {targets && (
              <>
                <Metric
                  label="Target (mean)"
                  value={number(targets.mean)}
                  delta={targets.upside === null ? null : `${signedPercent(targets.upside, 1)} vs price`}
                />
                <Metric label="Target (low)" value={number(targets.low)} />
                <Metric label="Target (high)" value={number(targets.high)} />
              </>
            )}
          </Metrics>
          {trends.length ? <Ratings trends={trends} /> : <Message>No analyst recommendations returned.</Message>}
        </>
      )}
    </Loaded>
  );
}

function Ratings({trends}: {trends: Schemas['RecommendationTrend'][]}) {
  return <Chart {...useMemo(() => ratingsFigure(trends), [trends])} />;
}

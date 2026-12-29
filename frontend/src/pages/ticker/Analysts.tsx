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
import {inLanguage, useLanguage} from '../../language';
import {t} from '../../texts';

export function Analysts({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(analystsQuery(symbol))}>
      {({consensus, opinions, targets, trends}) => (
        <>
          <Metrics columns={5}>
            <Metric
              label={t().analysts.consensus}
              value={consensus ? <span lang="en">{title(consensus)}</span> : NOTHING}
            />
            <Metric label={t().analysts.count} value={opinions || NOTHING} />
            {targets && (
              <>
                <Metric
                  label={t().analysts.mean}
                  value={number(targets.mean)}
                  delta={targets.upside === null ? null : t().analysts.againstPrice(signedPercent(targets.upside, 1))}
                />
                <Metric label={t().analysts.low} value={number(targets.low)} />
                <Metric label={t().analysts.high} value={number(targets.high)} />
              </>
            )}
          </Metrics>
          {trends.length ? <Ratings trends={trends} /> : <Message>{t().analysts.none}</Message>}
        </>
      )}
    </Loaded>
  );
}

function Ratings({trends}: {trends: Schemas['RecommendationTrend'][]}) {
  const language = useLanguage();
  return <Chart {...useMemo(() => inLanguage(language, () => ratingsFigure(trends)), [language, trends])} />;
}

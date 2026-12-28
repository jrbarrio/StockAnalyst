import {useQuery} from '@tanstack/react-query';
import type {Schemas} from '../../api/client';
import {newsQuery} from '../../api/queries';
import {ExternalLink} from '../../components/ExternalLink';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {localDate, localTime} from '../../format';
import {t} from '../../texts';

export function News({symbol}: {symbol: string}) {
  return (
    <Loaded query={useQuery(newsQuery(symbol))}>
      {articles =>
        articles.length ? (
          articles.map(article => <Article key={article.id} article={article} />)
        ) : (
          <Message>{t().tickers.noNews}</Message>
        )
      }
    </Loaded>
  );
}

function Article({article: {title, url, provider, published_at: published}}: {article: Schemas['NewsArticle']}) {
  const date = published && `${localDate(published)} ${localTime(published)}`;
  return (
    <article>
      <strong lang="en">
        <ExternalLink address={url}>{title}</ExternalLink>
      </strong>
      <p className="caption">{[provider, date].filter(Boolean).join(' · ')}</p>
    </article>
  );
}

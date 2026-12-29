import type {Schemas} from '../../api/client';
import {ExternalLink} from '../../components/ExternalLink';
import {big, number, percent} from '../../format';
import {t} from '../../texts';

interface Props {
  profile: Schemas['Profile'];
  statistics: Schemas['Statistics'];
}

export function Profile({profile, statistics: s}: Props) {
  const employees = profile.full_time_employees;
  const texts = t().company;
  const company = {
    [texts.sector]: profile.sector,
    [texts.industry]: profile.industry,
    [texts.country]: profile.country,
    [texts.city]: profile.city,
    [texts.employees]: employees ? number(employees, 0) : null,
  };
  return (
    <>
      <div className="summary-and-company">
        <div className="stack">
          <h2>{texts.summary}</h2>
          {profile.long_business_summary ? <p lang="en">{profile.long_business_summary}</p> : <p>{texts.noSummary}</p>}
          {profile.website && (
            <p>
              <ExternalLink address={profile.website}>{profile.website}</ExternalLink>
            </p>
          )}
        </div>
        <div className="stack">
          <h2>{texts.title}</h2>
          <Facts facts={company} />
        </div>
      </div>
      <h2>{texts.statistics}</h2>
      <div className="thirds">
        <Statistics
          title={texts.valuation}
          facts={{
            [texts.enterpriseValue]: big(s.enterprise_value),
            [texts.evToEbitda]: number(s.enterprise_to_ebitda),
            [texts.evToRevenue]: number(s.enterprise_to_revenue),
            [texts.priceToSales]: number(s.price_to_sales_trailing_12m),
            [texts.peg]: number(s.trailing_peg_ratio),
          }}
        />
        <Statistics
          title={texts.profitability}
          facts={{
            [texts.profitMargin]: percent(s.profit_margins),
            [texts.operatingMargin]: percent(s.operating_margins),
            [texts.returnOnAssets]: percent(s.return_on_assets),
            [texts.returnOnEquity]: percent(s.return_on_equity),
            [texts.revenueGrowth]: percent(s.revenue_growth),
          }}
        />
        <Statistics
          title={texts.balance}
          facts={{
            [texts.totalCash]: big(s.total_cash),
            [texts.totalDebt]: big(s.total_debt),
            [texts.debtToEquity]: number(s.debt_to_equity),
            [texts.currentRatio]: number(s.current_ratio),
            [texts.freeCashFlow]: big(s.free_cashflow),
          }}
        />
      </div>
    </>
  );
}

function Statistics({title, facts}: {title: string; facts: Record<string, string>}) {
  return (
    <div className="stack">
      <h4>{title}</h4>
      <Facts facts={facts} />
    </div>
  );
}

function Facts({facts}: {facts: Record<string, string | null>}) {
  return (
    <table className="facts">
      <tbody>
        {Object.entries(facts)
          .filter(([, value]) => value)
          .map(([label, value]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{value}</td>
            </tr>
          ))}
      </tbody>
    </table>
  );
}

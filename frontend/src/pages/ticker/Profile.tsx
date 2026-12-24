import type {Schemas} from '../../api/client';
import {ExternalLink} from '../../components/ExternalLink';
import {big, number, percent} from '../../format';

interface Props {
  profile: Schemas['Profile'];
  statistics: Schemas['Statistics'];
}

export function Profile({profile, statistics: s}: Props) {
  const employees = profile.full_time_employees;
  const company = {
    Sector: profile.sector,
    Industry: profile.industry,
    Country: profile.country,
    City: profile.city,
    Employees: employees ? number(employees, 0) : null,
  };
  return (
    <>
      <div className="summary-and-company">
        <div className="stack">
          <h2>Business summary</h2>
          <p>{profile.long_business_summary || 'No summary available.'}</p>
          {profile.website && (
            <p>
              <ExternalLink address={profile.website}>{profile.website}</ExternalLink>
            </p>
          )}
        </div>
        <div className="stack">
          <h2>Company</h2>
          <Facts facts={company} />
        </div>
      </div>
      <h2>Key statistics</h2>
      <div className="thirds">
        <Statistics
          title="Valuation"
          facts={{
            'Enterprise value': big(s.enterprise_value),
            'EV / EBITDA': number(s.enterprise_to_ebitda),
            'EV / revenue': number(s.enterprise_to_revenue),
            'Price / sales': number(s.price_to_sales_trailing_12m),
            'PEG ratio': number(s.trailing_peg_ratio),
          }}
        />
        <Statistics
          title="Profitability"
          facts={{
            'Profit margin': percent(s.profit_margins),
            'Operating margin': percent(s.operating_margins),
            'Return on assets': percent(s.return_on_assets),
            'Return on equity': percent(s.return_on_equity),
            'Revenue growth': percent(s.revenue_growth),
          }}
        />
        <Statistics
          title="Balance sheet"
          facts={{
            'Total cash': big(s.total_cash),
            'Total debt': big(s.total_debt),
            'Debt / equity': number(s.debt_to_equity),
            'Current ratio': number(s.current_ratio),
            'Free cash flow': big(s.free_cashflow),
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

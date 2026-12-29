import type {Schemas} from '../api/client';
import {t} from '../texts';
import type {CriterionValues} from '../texts/reasons';

type ScreenData = Schemas['Screen'];

const COLORS: Record<ScreenData['verdict'], string> = {
  all_met: 'green',
  timing_pending: 'orange',
  not_met: 'red',
};

export function Verdict({verdict}: {verdict: ScreenData['verdict']}) {
  return <strong className={`verdict ${COLORS[verdict]}`}>{t().verdicts[verdict]}</strong>;
}

/** Which of the criteria for undervalued stocks with continuous dividends the stock meets. */
export function Screen({screen}: {screen: ScreenData}) {
  const of = (group: string) => screen.criteria.filter(criterion => criterion.group === group);
  return (
    <div className="card stack">
      <p>
        <strong>{t().screen.title}</strong> <Verdict verdict={screen.verdict} />
        {` ${t().screen.counts(`${screen.fundamentals_met}/${screen.fundamentals}`, `${screen.timing_met}/${screen.timing}`)}`}
      </p>
      <div className="halves">
        <Criteria title={t().screen.fundamentals} criteria={of('fundamental')} />
        <Criteria title={t().screen.timing(screen.min_timing)} criteria={of('timing')} />
      </div>
      <p className="caption">{t().screen.notAdvice}</p>
    </div>
  );
}

function Criteria({title, criteria}: {title: string; criteria: Schemas['Criterion'][]}) {
  return (
    <div className="stack">
      <h4>{title}</h4>
      {criteria.map(({key, met, values}) => {
        const {name, detail, unknown} = t().criteria[key];
        const compared = values as CriterionValues;
        return (
          <p key={key}>
            <span className={met ? 'green' : met === null ? 'muted' : 'red'}>
              {met ? '✓' : met === null ? '–' : '✗'}
            </span>
            {` ${name(compared)} `}
            <span className="muted">· {met === null ? unknown : detail(compared)}</span>
          </p>
        );
      })}
    </div>
  );
}

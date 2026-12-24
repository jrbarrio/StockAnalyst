import type {Schemas} from '../api/client';
import {capitalize} from '../format';

type ScreenData = Schemas['Screen'];

const COLORS: Record<ScreenData['verdict'], string> = {
  'all criteria met': 'green',
  'fundamentals met, timing signals pending': 'orange',
  'fundamentals not met': 'red',
};

export function Verdict({verdict}: {verdict: ScreenData['verdict']}) {
  return <strong className={`verdict ${COLORS[verdict]}`}>{capitalize(verdict)}</strong>;
}

/** Which of the criteria for undervalued stocks with continuous dividends the stock meets. */
export function Screen({screen}: {screen: ScreenData}) {
  const of = (group: string) => screen.criteria.filter(criterion => criterion.group === group);
  return (
    <div className="card stack">
      <p>
        <strong>Dividend value criteria:</strong> <Verdict verdict={screen.verdict} />
        {` (${screen.fundamentals_met}/${screen.fundamentals} fundamentals, ${screen.timing_met}/${screen.timing} timing signals)`}
      </p>
      <div className="halves">
        <Criteria title="Fundamentals (all needed)" criteria={of('fundamental')} />
        <Criteria title={`Timing (at least ${screen.min_timing})`} criteria={of('timing')} />
      </div>
      <p className="caption">
        A mechanical check of your criteria for undervalued stocks with continuous dividends, not investment advice.
      </p>
    </div>
  );
}

function Criteria({title, criteria}: {title: string; criteria: Schemas['Criterion'][]}) {
  return (
    <div className="stack">
      <h4>{title}</h4>
      {criteria.map(({name, met, detail}) => (
        <p key={name}>
          <span className={met ? 'green' : met === null ? 'muted' : 'red'}>{met ? '✓' : met === null ? '–' : '✗'}</span>
          {` ${name} `}
          <span className="muted">· {detail}</span>
        </p>
      ))}
    </div>
  );
}

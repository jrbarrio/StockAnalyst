import {useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {statementQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {statementFigure} from '../../charts/ticker';
import {Choice} from '../../components/Choice';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {big} from '../../format';
import {useRemembered} from '../../remembered';
import {inLanguage, useLanguage} from '../../language';
import {t} from '../../texts';

type Statement = Schemas['Statement'];
const STATEMENTS: Statement[] = ['income_stmt', 'balance_sheet', 'cashflow'];
const FREQUENCIES: Schemas['Frequency'][] = ['annual', 'quarterly'];

export function Financials({symbol}: {symbol: string}) {
  const [statement, setStatement] = useRemembered<Statement>('statement', 'income_stmt');
  const [frequency, setFrequency] = useRemembered<Schemas['Frequency']>('statement frequency', 'annual');
  const query = useQuery(statementQuery(symbol, statement, frequency));
  return (
    <>
      <div className="row">
        <Choice
          label={t().financials.statement}
          options={STATEMENTS}
          names={t().statements}
          value={statement}
          onChange={setStatement}
        />
        <Choice
          label={t().financials.frequency}
          options={FREQUENCIES}
          names={t().financials.frequencies}
          value={frequency}
          onChange={setFrequency}
        />
      </div>
      <Loaded query={query}>
        {data =>
          data.lines.length ? (
            <StatementTable data={data} statement={statement} />
          ) : (
            <Message>{t().financials.none}</Message>
          )
        }
      </Loaded>
    </>
  );
}

function StatementTable({data, statement}: {data: Schemas['FinancialStatement']; statement: Statement}) {
  const language = useLanguage();
  const figure = useMemo(
    () => inLanguage(language, () => statementFigure(data, statement)),
    [language, data, statement],
  );
  return (
    <>
      {figure && <Chart {...figure} />}
      <DataTable
        headers={['', ...data.periods]}
        rows={data.lines.map(({name, values}) => [name, ...values.map(big)])}
      />
    </>
  );
}

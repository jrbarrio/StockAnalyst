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

type Statement = Schemas['Statement'];
const STATEMENTS = {
  'Income statement': 'income_stmt',
  'Balance sheet': 'balance_sheet',
  'Cash flow': 'cashflow',
} as const;
const FREQUENCIES = {Annual: 'annual', Quarterly: 'quarterly'} as const;

export function Financials({symbol}: {symbol: string}) {
  const [label, setLabel] = useRemembered<keyof typeof STATEMENTS>('statement', 'Income statement');
  const [frequency, setFrequency] = useRemembered<keyof typeof FREQUENCIES>('statement frequency', 'Annual');
  const statement = STATEMENTS[label];
  const query = useQuery(statementQuery(symbol, statement, FREQUENCIES[frequency]));
  return (
    <>
      <div className="row">
        <Choice
          label="Statement"
          options={Object.keys(STATEMENTS) as (keyof typeof STATEMENTS)[]}
          value={label}
          onChange={setLabel}
        />
        <Choice
          label="Frequency"
          options={Object.keys(FREQUENCIES) as (keyof typeof FREQUENCIES)[]}
          value={frequency}
          onChange={setFrequency}
        />
      </div>
      <Loaded query={query}>
        {data =>
          data.lines.length ? (
            <StatementTable data={data} statement={statement} />
          ) : (
            <Message>No data returned for this statement.</Message>
          )
        }
      </Loaded>
    </>
  );
}

function StatementTable({data, statement}: {data: Schemas['FinancialStatement']; statement: Statement}) {
  const figure = useMemo(() => statementFigure(data, statement), [data, statement]);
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

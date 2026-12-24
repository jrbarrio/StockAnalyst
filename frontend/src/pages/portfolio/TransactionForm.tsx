import {type FormEvent, useState} from 'react';
import {ApiError, request, type Schemas, stopsThePage} from '../../api/client';
import {useChange} from '../../api/queries';
import {Field} from '../../components/Field';
import {Message} from '../../components/Message';
import {general, localDate, number} from '../../format';

type Type = Schemas['NewTransaction']['type'];
const TYPES: Record<Type, string> = {
  buy: 'Buy',
  company_equity: 'Company equity',
  scrip: 'Scrip dividend',
  sell: 'Sell',
};

function emptyForm() {
  return {symbol: '', type: 'buy' as Type, date: localDate(new Date()), shares: '', price: ''};
}

/** What couldn't be sent, for when the page comes back: an outage replaces all of it. */
let unsent: ReturnType<typeof emptyForm> | null = null;

export function TransactionForm() {
  const [form, setForm] = useState(() => unsent ?? emptyForm());
  const [problem, setProblem] = useState<string | null>(null);
  const record = useChange((body: Schemas['NewTransaction']) => request('post', '/api/transactions', {body}));
  const change = (name: keyof typeof form) => ({
    value: form[name],
    onChange: (event: {target: {value: string}}) => setForm({...form, [name]: event.target.value}),
  });

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (record.isPending) return;
    record.reset();
    const symbol = form.symbol.trim().toUpperCase();
    const wrong = unreadable(event.currentTarget);
    const rejected = wrong.length
      ? `Check these values: ${wrong.join(', ')}.`
      : !symbol
        ? 'Enter a ticker.'
        : !form.date
          ? 'Enter the date.'
          : null;
    setProblem(rejected);
    if (rejected) return;
    unsent = null;
    try {
      await record.mutateAsync({...form, symbol, shares: amount(form.shares), price: amount(form.price)});
      setForm(emptyForm());
    } catch (error) {
      // shown below; the form stays as it is, to correct it
      if (error instanceof ApiError && stopsThePage(error)) unsent = form;
    }
  }

  const error = problem ?? record.error?.message;
  return (
    <>
      <form className="card transaction-form" onSubmit={submit} noValidate>
        <Field
          label="Ticker"
          help={
            'Any Yahoo Finance symbol. Madrid-listed stocks end in .MC, e.g. TEF.MC. Crypto looks like ' + 'BTC-EUR.'
          }
        >
          {id => <input id={id} {...change('symbol')} placeholder="e.g. TEF.MC" autoComplete="off" />}
        </Field>
        <Field
          label="Type"
          help={
            'Company equity: shares bought through a company equity plan (e.g. an employee stock purchase ' +
            'plan). Scrip dividend: new shares received instead of a cash dividend; they cost nothing.'
          }
        >
          {id => (
            <select id={id} {...change('type')}>
              {Object.entries(TYPES).map(([type, label]) => (
                <option key={type} value={type}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Date">{id => <input id={id} type="date" {...change('date')} />}</Field>
        <Field label="Shares">
          {id => <input id={id} type="number" step="any" {...change('shares')} placeholder="e.g. 100" />}
        </Field>
        <Field
          label="Price per share"
          help={
            "In the ticker's currency. Leave empty to use that day's closing price. For a scrip " +
            'dividend, what each share received was worth.'
          }
        >
          {id => <input id={id} type="number" step="any" {...change('price')} placeholder="Day's close" />}
        </Field>
        <button type="submit" className="button primary" disabled={record.isPending}>
          Record
        </button>
      </form>
      {record.isPending && (
        <p className="caption" role="status">
          Loading {record.variables.symbol}…
        </p>
      )}
      {error && <Message kind="error">{error}</Message>}
      {record.isSuccess && !problem && <Message kind="success">{confirmation(record.data)}</Message>}
    </>
  );
}

/** The labels of the fields whose text isn't a number or a date. Their value is empty, as if nothing had been entered. */
function unreadable(form: HTMLFormElement) {
  return [...form.querySelectorAll('input')]
    .filter(input => input.validity.badInput)
    .map(input => input.labels?.[0]?.textContent?.toLowerCase());
}

function amount(text: string) {
  return text === '' ? null : Number(text);
}

function confirmation({type, shares, symbol, date, price}: Schemas['RecordedTransaction']) {
  if (type === 'scrip') {
    return `Received ${general(shares)} ${symbol} as a scrip dividend on ${date}, worth ${number(price, 4)} each.`;
  }
  const verb = {buy: 'Bought', company_equity: 'Bought (company equity)', sell: 'Sold'}[type];
  return `${verb} ${general(shares)} ${symbol} on ${date} at ${number(price, 4)}.`;
}

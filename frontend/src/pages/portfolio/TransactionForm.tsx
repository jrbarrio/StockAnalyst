import {type FormEvent, useEffect, useRef, useState} from 'react';
import {request, type Schemas, textOf} from '../../api/client';
import {useChange} from '../../api/queries';
import {Field} from '../../components/Field';
import {Message} from '../../components/Message';
import {general, number} from '../../format';
import {currentLanguage} from '../../language';
import {t, type Text} from '../../texts';
import {readTyped, type Typed} from './typedNumber';
import {emptyForm, unrecorded} from './unrecorded';

export function TransactionForm() {
  const [form, setForm] = useState(() => unrecorded.form ?? emptyForm());
  const [problem, setProblem] = useState<{text: Text} | null>(null);
  const isShown = useShown();
  const record = useChange((body: Schemas['NewTransaction']) => request('post', '/api/transactions', {body}));
  const change = (name: Exclude<keyof typeof form, 'typedIn'>) => ({
    value: form[name],
    onChange: (event: {target: {value: string}}) => {
      const changed = {
        ...form,
        [name]: event.target.value,
        // What is left of a number typed in another language is still of that one.
        ...(name in form.typedIn && !form[name] && {typedIn: {...form.typedIn, [name]: currentLanguage()}}),
      };
      unrecorded.form = changed;
      setForm(changed);
    },
  });

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (record.isPending) return;
    record.reset();
    const symbol = form.symbol.trim().toUpperCase();
    const {typedIn, type, date} = form;
    const [shares, price] = [readTyped(form.shares, typedIn.shares), readTyped(form.price, typedIn.price)];
    const wrong = (
      [
        hasBadDate(event.currentTarget) && 'date',
        shares === 'unreadable' && 'shares',
        price === 'unreadable' && 'pricePerShare',
      ] as const
    ).filter(name => name !== false);
    const rejected: Text | null = wrong.length
      ? ({form: texts, words}) =>
          texts.checkValues(
            wrong
              .map(name => words[name])
              .join(', ')
              .toLowerCase(),
          )
      : !symbol
        ? texts => texts.form.enterTicker
        : !date
          ? texts => texts.form.enterDate
          : (twoWays('shares', form.shares, shares) ?? twoWays('pricePerShare', form.price, price));
    setProblem(rejected && {text: rejected});
    if (rejected) return;
    unrecorded.form = null; // while it is being recorded, another page that goes back to this one doesn't offer to record it again
    try {
      await record.mutateAsync({symbol, type, date, shares: numberOf(shares), price: numberOf(price)});
      setForm(emptyForm());
      if (isShown.current) unrecorded.form = null; // what was typed meanwhile goes too
    } catch {
      unrecorded.form ??= form; // shown below, to correct it
    }
  }

  const error = problem?.text ?? (record.isError ? textOf(record.error) : null);
  const {form: texts, words} = t();
  return (
    <>
      <form className="card transaction-form" onSubmit={submit} noValidate>
        <Field label={words.ticker} help={texts.tickerHelp}>
          {id => <input id={id} {...change('symbol')} placeholder={texts.tickerExample} autoComplete="off" />}
        </Field>
        <Field label={words.type} help={texts.typeHelp}>
          {id => (
            <select id={id} {...change('type')}>
              {Object.entries(t().transactionTypes).map(([type, label]) => (
                <option key={type} value={type}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={words.date}>{id => <input id={id} type="date" {...change('date')} />}</Field>
        <Field label={words.shares}>
          {id => <input id={id} {...change('shares')} {...NUMERIC} placeholder={texts.sharesExample} />}
        </Field>
        <Field label={words.pricePerShare} help={texts.priceHelp}>
          {id => <input id={id} {...change('price')} {...NUMERIC} placeholder={texts.daysClose} />}
        </Field>
        <button type="submit" className="button primary" disabled={record.isPending}>
          {texts.record}
        </button>
      </form>
      {record.isPending && (
        <p className="caption" role="status">
          {t().common.loadingTicker(record.variables.symbol)}
        </p>
      )}
      {error && <Message kind="error">{error(t())}</Message>}
      {record.isSuccess && !problem && <Message kind="success">{confirmation(record.data)}</Message>}
    </>
  );
}

const NUMERIC = {inputMode: 'decimal', autoComplete: 'off'} as const; // the keyboard of a phone

/** Whether part of the date is missing or impossible: its value is empty then, as if nothing had been entered. */
function hasBadDate(form: HTMLFormElement) {
  return form.querySelector<HTMLInputElement>('input[type="date"]')!.validity.badInput;
}

/** What to say of a number that can be two. */
function twoWays(name: 'shares' | 'pricePerShare', written: string, typed: Typed): Text | null {
  if (typeof typed === 'string' || 'number' in typed) return null;
  return ({form, words}) => form.twoWays(words[name], written.trim(), typed.withDecimals, typed.without);
}

function numberOf(typed: Typed) {
  return typeof typed === 'object' && 'number' in typed ? typed.number : null;
}

/** Whether the component is still on the page. */
function useShown() {
  const shown = useRef(true);
  useEffect(() => {
    shown.current = true;
    return () => {
      shown.current = false;
    };
  }, []);
  return shown;
}

function confirmation({type, shares, symbol, date, price}: Schemas['RecordedTransaction']) {
  return t().form.recorded[type](general(shares), symbol, date, number(price, 4));
}

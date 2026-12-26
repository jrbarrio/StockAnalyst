import {type ReactNode, useEffect, useId, useRef, useState, useSyncExternalStore} from 'react';
import type {Schemas} from '../../api/client';
import {Message} from '../../components/Message';
import {general, number} from '../../format';
import {DIVIDEND_KINDS, TRANSACTION_TYPES} from '../../labels';
import {importing, type Preview, type State} from './importing';

const ROWS_SHOWN = 20;

function useImport() {
  return useSyncExternalStore(importing.subscribe, importing.current);
}

export function ImportButton() {
  const open = useImport().step !== 'closed';
  const button = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(open);
  useEffect(() => {
    if (wasOpen.current && !open) button.current?.focus();
    wasOpen.current = open;
  }, [open]);
  return (
    <button
      ref={button}
      type="button"
      className="button"
      aria-expanded={open}
      disabled={open}
      onClick={() => importing.open()}
    >
      Import
    </button>
  );
}

/** Add the transactions of a file: choose it, see what it would do and confirm it. */
export function ImportPanel() {
  const state = useImport();
  const panel = useRef<HTMLElement>(null);
  const title = useId();
  useEffect(() => {
    // The button just pressed may have gone or be disabled, and with it the place of who uses the keyboard.
    if (document.activeElement?.matches('body, :disabled')) panel.current?.focus();
  }, [state.step]);
  if (state.step === 'closed') return null;
  return (
    <section ref={panel} className="card import" aria-labelledby={title} tabIndex={-1}>
      <h5 id={title}>Import transactions</h5>
      <Step state={state} />
    </section>
  );
}

function Step({state}: {state: Exclude<State, {step: 'closed'}>}) {
  switch (state.step) {
    case 'choosing':
      return (
        <>
          {state.notice && <Message kind={state.notice.kind}>{state.notice.text}</Message>}
          <p>
            Choose a CSV or Excel (.xlsx) file, such as those that Export gives. Its transactions and marked dividends
            are added to yours: nothing is changed or deleted, and you see what will be added before anything is
            recorded.
          </p>
          <p className="caption">Up to 5 MB, 5,000 rows and 50 tickers that aren't in the app yet.</p>
          <Actions>
            <FileChooser label="Choose a file" primary />
            <CancelButton />
          </Actions>
        </>
      );
    case 'chosen':
      return (
        <>
          <FileName state={state} />
          {state.notice && <Message kind={state.notice.kind}>{state.notice.text}</Message>}
          <Actions>
            <button type="button" className="button primary" onClick={() => void importing.checkAgain()}>
              Check it again
            </button>
            <FileChooser />
            <CancelButton />
          </Actions>
        </>
      );
    case 'checking':
    case 'downloading':
      return (
        <>
          <FileName state={state} />
          <p role="status">
            {state.step === 'checking'
              ? 'Checking the file…'
              : `Downloading ${state.number} of ${state.total}: ${state.symbol}…`}
          </p>
          <Actions>
            <button type="button" className="button" onClick={() => importing.stop()}>
              Stop
            </button>
            <FileChooser />
          </Actions>
        </>
      );
    case 'paused':
      return (
        <>
          <FileName state={state} />
          <Message kind={state.notice.kind}>{state.notice.text}</Message>
          <Actions>
            <button type="button" className="button primary" onClick={() => void importing.retry()}>
              Try again
            </button>
            <FileChooser />
            <CancelButton />
          </Actions>
        </>
      );
    case 'preview':
    case 'saving':
      return <PreviewStep state={state} />;
    case 'done':
      return (
        <>
          <Message kind="success">{`Added ${described(state.imported)}.`}</Message>
          <Actions>
            <button type="button" className="button" onClick={() => importing.close()}>
              Close
            </button>
            <FileChooser />
          </Actions>
        </>
      );
  }
}

function PreviewStep({state}: {state: Extract<State, {step: 'preview' | 'saving'}>}) {
  const {preview} = state;
  const saving = state.step === 'saving';
  const blocked = state.step === 'preview' && state.unknown.length > 0;
  const counts = {transactions: preview.added.length, dividends: preview.dividends_added.length};
  return (
    <>
      <FileName state={state} />
      {state.step === 'preview' && state.notice && <Message kind={state.notice.kind}>{state.notice.text}</Message>}
      {state.step === 'preview' && <Verdict preview={preview} unknown={state.unknown} />}
      {!preview.problems.length && !blocked && <PreviewLists preview={preview} />}
      {saving && <p role="status">Adding {described(counts)}…</p>}
      <Actions>
        {preview.agreed && (
          <button type="button" className="button primary" disabled={saving} onClick={() => void importing.confirm()}>
            Add {described(counts)}
          </button>
        )}
        {!saving && <FileChooser />}
        {!saving && <CancelButton />}
      </Actions>
    </>
  );
}

/** What is wrong with the file, or what the customer should know before confirming. */
function Verdict({preview, unknown}: {preview: Preview; unknown: Preview['missing']}) {
  const problems = [
    ...unknown.map(({symbol, rows}) => ({
      where: `Row${rows.length > 1 ? 's' : ''} ${shortened(rows)}`,
      message: `Yahoo Finance has no data for "${symbol}". Correct the ticker.`,
    })),
    ...preview.problems.map(({sheet, row, message}) => ({
      where: row === null ? NO_ROW : `${sheet ? `${sheet}, row` : 'Row'} ${row}`,
      message,
    })),
  ];
  const later = preview.missing.length - unknown.length;
  return (
    <>
      {problems.length > 0 && (
        <>
          <Message kind="error">
            Nothing can be imported until this is corrected. Correct it in the file, save it and choose it again.
          </Message>
          <LongTable title="What is wrong" columns={['Where', 'Problem']}>
            {problems.map(({where, message}, index) => (
              <tr key={index}>
                <td>{where}</td>
                <td>{message}</td>
              </tr>
            ))}
          </LongTable>
          {later > 0 && (
            <p className="caption">
              The file also has {plural(later, 'ticker')} whose data will be downloaded once this is right.
            </p>
          )}
        </>
      )}
      {!problems.length && !preview.agreed && (
        <Message>
          {preview.dividends_kept.length
            ? 'There is nothing to add: everything in the file is already recorded, or marked the other way.'
            : 'Everything in the file is already recorded: there is nothing to add.'}
        </Message>
      )}
      {!problems.length && <RowsToCheck added={preview.added} />}
      {preview.unused_columns.length > 0 && (
        <Message kind="warning">{`These columns are not used: ${preview.unused_columns.join(', ')}.`}</Message>
      )}
      {!problems.length && preview.missing_rates.length > 0 && (
        <Message kind="warning">
          {`An exchange rate could not be downloaded. After importing, your portfolio can't be valued until it is loaded with \`make load TICKERS="${preview.missing_rates.join(' ')}"\`.`}
        </Message>
      )}
    </>
  );
}

/** What can be imported, but may be a mistake. */
function RowsToCheck({added}: {added: Preview['added']}) {
  const far = added.filter(({far_close: close}) => close !== null).map(({row}) => row);
  const likeSplit = added.filter(({like_split: split}) => split !== null).map(({row}) => row);
  const retyped = added.filter(({recorded_as: recorded}) => recorded !== null).map(({row}) => row);
  return (
    <>
      {far.length > 0 && (
        <Message kind="warning">
          {`Check the price in row${far.length > 1 ? 's' : ''} ${shortened(far)}: it is very far from that day's close. A spreadsheet may have taken a decimal comma for one of thousands.`}
        </Message>
      )}
      {retyped.length > 0 && (
        <Message kind="warning">
          {`Check row${retyped.length > 1 ? 's' : ''} ${shortened(retyped)}: already recorded with another type, perhaps because you changed it after exporting the file. If you confirm, ${retyped.length > 1 ? 'they are' : 'it is'} added as well.`}
        </Message>
      )}
      {likeSplit.length > 0 && (
        <Message kind="warning">
          {`Check row${likeSplit.length > 1 ? 's' : ''} ${shortened(likeSplit)}: ${likeSplit.length > 1 ? 'they look' : 'it looks'} like shares that a split already adds, and would count twice. After importing, the page asks whether they are the same.`}
        </Message>
      )}
    </>
  );
}

const NO_ROW = '–';

function PreviewLists({preview}: {preview: Preview}) {
  return (
    <>
      <TransactionList title="To add" transactions={preview.added} />
      <DividendList title="Dividend choices to add" dividends={preview.dividends_added} />
      <DividendList
        title="Dividend choices recorded the other way, which stay as they are"
        dividends={preview.dividends_kept}
      />
      <TransactionList title="Already recorded, and skipped" transactions={preview.skipped} />
      <DividendList title="Dividend choices already recorded, and skipped" dividends={preview.dividends_skipped} />
    </>
  );
}

function TransactionList({title, transactions}: {title: string; transactions: Schemas['FileTransaction'][]}) {
  return (
    <LongTable title={title} columns={['Row', 'Date', 'Ticker', 'Type', 'Shares', 'Price']}>
      {transactions.map(
        ({
          row,
          date,
          symbol,
          type,
          shares,
          price,
          currency,
          at_close: atClose,
          far_close: farClose,
          recorded_as: recorded,
          like_split: likeSplit,
        }) => (
          <tr key={row}>
            <td>{row}</td>
            <td>{date}</td>
            <td>
              <strong>{symbol}</strong>
            </td>
            <td>
              {TRANSACTION_TYPES[type]}
              {recorded && ` (already recorded as ${TRANSACTION_TYPES[recorded]})`}
            </td>
            <td>
              {general(shares)}
              {likeSplit && ` (like the split of ${likeSplit})`}
            </td>
            <td>
              {wholePrice(price)} {currency}
              {atClose && " (day's close)"}
              {farClose !== null && ` (that day it closed at ${wholePrice(farClose)})`}
            </td>
          </tr>
        ),
      )}
    </LongTable>
  );
}

function DividendList({title, dividends}: {title: string; dividends: Schemas['FileDividend'][]}) {
  return (
    <LongTable title={title} columns={['Row', 'Ex-dividend date', 'Ticker', 'Received as']}>
      {dividends.map(({row, symbol, ex_date: exDate, kind, has_dividend: hasDividend}) => (
        <tr key={row}>
          <td>{row}</td>
          <td>{exDate}</td>
          <td>
            <strong>{symbol}</strong>
          </td>
          <td>
            {DIVIDEND_KINDS[kind]}
            {!hasDividend && ' (there is no dividend on this date, so it changes nothing)'}
          </td>
        </tr>
      ))}
    </LongTable>
  );
}

function LongTable({title, columns, children}: {title: string; columns: string[]; children: ReactNode[]}) {
  const [whole, setWhole] = useState(false);
  const id = useId();
  if (!children.length) return null;
  return (
    <div>
      <h6 id={id}>
        {title} ({children.length})
      </h6>
      <div className="wide-table">
        <table className="list" aria-labelledby={id}>
          <thead>
            <tr>
              {columns.map(column => (
                <th key={column} scope="col">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{whole ? children : children.slice(0, ROWS_SHOWN)}</tbody>
        </table>
      </div>
      {!whole && children.length > ROWS_SHOWN && (
        <button type="button" className="button" onClick={() => setWhole(true)}>
          Show the other {(children.length - ROWS_SHOWN).toLocaleString('en')}
        </button>
      )}
    </div>
  );
}

function Actions({children}: {children: ReactNode}) {
  return <div className="file-actions">{children}</div>;
}

function FileName({state}: {state: {file: {name: string}}}) {
  return (
    <p>
      File: <strong>{state.file.name}</strong>
    </p>
  );
}

function FileChooser({label = 'Choose another file', primary = false}: {label?: string; primary?: boolean}) {
  return (
    <label className={`button file-chooser${primary ? ' primary' : ''}`}>
      {label}
      <input
        type="file"
        accept=".csv,.xlsx"
        onChange={({target}) => {
          const file = target.files?.[0];
          if (file) void importing.choose(file);
          target.value = ''; // so that the same file can be chosen again once corrected
        }}
      />
    </label>
  );
}

function CancelButton() {
  return (
    <button type="button" className="button" onClick={() => importing.close()}>
      Cancel
    </button>
  );
}

function described({transactions, dividends}: Schemas['Imported']) {
  const parts = [transactions && plural(transactions, 'transaction'), dividends && plural(dividends, 'choice')];
  return parts.filter(Boolean).join(' and ');
}

/** With the 8 decimals that are recorded, and at least 4. */
function wholePrice(price: number) {
  return number(price, 8).replace(/0{1,4}$/, '');
}

function plural(count: number, noun: string) {
  return `${count.toLocaleString('en')} ${noun}${count === 1 ? '' : 's'}`;
}

function shortened(rows: number[]) {
  return rows.length > 5 ? `${rows.slice(0, 5).join(', ')} and ${rows.length - 5} more` : rows.join(', ');
}

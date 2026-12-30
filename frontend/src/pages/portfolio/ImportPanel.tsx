import {type ReactNode, useEffect, useId, useRef, useState, useSyncExternalStore} from 'react';
import type {Schemas} from '../../api/client';
import {Message} from '../../components/Message';
import {hasMovedOn} from '../../components/presses';
import {general, number} from '../../format';
import {importing, type Preview, type State} from './importing';
import {reasonText, t} from '../../texts';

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
      {t().importing.button}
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
    if (document.activeElement?.matches('body, :disabled') && !hasMovedOn()) panel.current?.focus();
  }, [state.step]);
  if (state.step === 'closed') return null;
  return (
    <section ref={panel} className="card import" aria-labelledby={title} tabIndex={-1}>
      <h5 id={title}>{t().importing.title}</h5>
      <Step state={state} />
    </section>
  );
}

function Step({state}: {state: Exclude<State, {step: 'closed'}>}) {
  switch (state.step) {
    case 'choosing':
      return (
        <>
          {state.notice && <Message kind={state.notice.kind}>{state.notice.text(t())}</Message>}
          <p>{t().importing.introduction}</p>
          <p className="caption">{t().importing.limits}</p>
          <Actions>
            <FileChooser label={t().importing.choose} primary />
            <CancelButton />
          </Actions>
        </>
      );
    case 'chosen':
      return (
        <>
          <FileName state={state} />
          {state.notice && <Message kind={state.notice.kind}>{state.notice.text(t())}</Message>}
          <Actions>
            <button type="button" className="button primary" onClick={() => void importing.checkAgain()}>
              {t().importing.checkAgain}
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
              ? t().importing.checking
              : t().importing.downloading(state.number, state.total, state.symbol)}
          </p>
          <Actions>
            <button type="button" className="button" onClick={() => importing.stop()}>
              {t().common.stop}
            </button>
            <FileChooser />
          </Actions>
        </>
      );
    case 'paused':
      return (
        <>
          <FileName state={state} />
          <Message kind={state.notice.kind}>{state.notice.text(t())}</Message>
          <Actions>
            <button type="button" className="button primary" onClick={() => void importing.retry()}>
              {t().common.tryAgain}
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
          <Message kind="success">{t().importing.added(described(state.imported))}</Message>
          <Actions>
            <button type="button" className="button" onClick={() => importing.close()}>
              {t().common.close}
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
      {state.step === 'preview' && state.notice && <Message kind={state.notice.kind}>{state.notice.text(t())}</Message>}
      {state.step === 'preview' && <Verdict preview={preview} unknown={state.unknown} />}
      {!preview.problems.length && !blocked && <PreviewLists preview={preview} />}
      {saving && <p role="status">{t().importing.adding(described(counts))}</p>}
      <Actions>
        {preview.agreed && (
          <button type="button" className="button primary" disabled={saving} onClick={() => void importing.confirm()}>
            {t().importing.add(described(counts))}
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
  const texts = t().importing;
  const problems = [
    ...unknown.map(({symbol, rows}) => ({
      where: (rows.length > 1 ? texts.rowsAt : texts.rowAt)(shortened(rows)),
      message: texts.unknownTicker(symbol),
    })),
    ...preview.problems.map(({sheet, row, reason, values}) => ({
      where: row === null ? NO_ROW : sheet ? texts.rowInSheet(sheet, row) : texts.rowAt(String(row)),
      message: reasonText(reason, values)(t()),
    })),
  ];
  const later = preview.missing.length - unknown.length;
  return (
    <>
      {problems.length > 0 && (
        <>
          <Message kind="error">{texts.nothingUntilCorrected}</Message>
          <LongTable title={texts.wrong} columns={[texts.where, texts.problem]}>
            {problems.map(({where, message}, index) => (
              <tr key={index}>
                <td>{where}</td>
                <td>{message}</td>
              </tr>
            ))}
          </LongTable>
          {later > 0 && <p className="caption">{texts.later(later)}</p>}
        </>
      )}
      {!problems.length && !preview.agreed && (
        <Message>{preview.dividends_kept.length ? texts.nothingToAddKept : texts.nothingToAdd}</Message>
      )}
      {!problems.length && <RowsToCheck added={preview.added} />}
      {preview.unused_columns.length > 0 && (
        <Message kind="warning">{texts.unusedColumns(preview.unused_columns.join(', '))}</Message>
      )}
      {!problems.length && preview.missing_rates.length > 0 && (
        <Message kind="warning">{texts.missingRates(preview.missing_rates.join(' '))}</Message>
      )}
    </>
  );
}

/** What can be imported, but may be a mistake. */
function RowsToCheck({added}: {added: Preview['added']}) {
  const far = added.filter(({far_close: close}) => close !== null).map(({row}) => row);
  const likeSplit = added.filter(({like_split: split}) => split !== null).map(({row}) => row);
  const retyped = added.filter(({recorded_as: recorded}) => recorded !== null).map(({row}) => row);
  const texts = t().importing;
  return (
    <>
      {far.length > 0 && <Message kind="warning">{texts.farPrices(shortened(far), far.length)}</Message>}
      {retyped.length > 0 && <Message kind="warning">{texts.retyped(shortened(retyped), retyped.length)}</Message>}
      {likeSplit.length > 0 && (
        <Message kind="warning">{texts.likeSplit(shortened(likeSplit), likeSplit.length)}</Message>
      )}
    </>
  );
}

const NO_ROW = '–';

function PreviewLists({preview}: {preview: Preview}) {
  return (
    <>
      <TransactionList title={t().importing.toAdd} transactions={preview.added} />
      <DividendList title={t().importing.choicesToAdd} dividends={preview.dividends_added} />
      <DividendList title={t().importing.choicesKept} dividends={preview.dividends_kept} />
      <TransactionList title={t().importing.skipped} transactions={preview.skipped} />
      <DividendList title={t().importing.choicesSkipped} dividends={preview.dividends_skipped} />
    </>
  );
}

function TransactionList({title, transactions}: {title: string; transactions: Schemas['FileTransaction'][]}) {
  const {words, importing: texts, transactionTypes} = t();
  return (
    <LongTable title={title} columns={[texts.row, words.date, words.ticker, words.type, words.shares, words.price]}>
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
              {transactionTypes[type]}
              {recorded && ` ${texts.recordedAs(transactionTypes[recorded])}`}
            </td>
            <td>
              {general(shares)}
              {likeSplit && ` ${texts.likeSplitOf(likeSplit)}`}
            </td>
            <td>
              {wholePrice(price)} {currency}
              {atClose && ` ${texts.daysClose}`}
              {farClose !== null && ` ${texts.closedAt(wholePrice(farClose))}`}
            </td>
          </tr>
        ),
      )}
    </LongTable>
  );
}

function DividendList({title, dividends}: {title: string; dividends: Schemas['FileDividend'][]}) {
  return (
    <LongTable
      title={title}
      columns={[t().importing.row, t().words.exDividendDate, t().words.ticker, t().words.receivedAs]}
    >
      {dividends.map(({row, symbol, ex_date: exDate, kind, has_dividend: hasDividend}) => (
        <tr key={row}>
          <td>{row}</td>
          <td>{exDate}</td>
          <td>
            <strong>{symbol}</strong>
          </td>
          <td>
            {t().dividendKinds[kind]}
            {!hasDividend && ` ${t().importing.noDividend}`}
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
          {t().importing.showOthers(number(children.length - ROWS_SHOWN, 0))}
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
      {t().importing.file} <strong>{state.file.name}</strong>
    </p>
  );
}

function FileChooser({label = t().importing.chooseAnother, primary = false}: {label?: string; primary?: boolean}) {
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
      {t().common.cancel}
    </button>
  );
}

function described({transactions, dividends}: Schemas['Imported']) {
  return t().importing.things(transactions, dividends, count => number(count, 0));
}

/** With the 8 decimals that are recorded, and at least 4. */
function wholePrice(price: number) {
  return number(price, 8).replace(/0{1,4}$/, '');
}

/** The numbers of the rows, or of the first ones if there are many. */
function shortened(rows: number[]) {
  return rows.length > 5 ? t().importing.someRows(rows.slice(0, 5).join(', '), rows.length - 5) : rows.join(', ');
}

import {type FormEvent, useRef, useState} from 'react';
import {Link} from 'react-router';
import {request, type Schemas} from '../api/client';
import {useChange} from '../api/queries';
import {Change} from '../components/Change';
import {Help} from '../components/Help';
import {Icon} from '../components/Icon';
import {InSidebar} from '../components/Layout';
import {Message} from '../components/Message';
import {Section} from '../components/Section';

type Ticker = Schemas['FollowedTicker'];

interface Props {
  tickers: Ticker[];
  selected: string | undefined;
  onSelect: (symbol: string) => void;
  onRemove: (ticker: Ticker) => Promise<void>;
  problem: string | undefined;
}

/** The tickers owned and those under observation, in the sidebar. */
export function TickerLists({tickers, selected, onSelect, onRemove, problem}: Props) {
  const owned = tickers.filter(ticker => ticker.owned),
    observed = tickers.filter(ticker => !ticker.owned);
  const button = (ticker: Ticker) => (
    <button
      type="button"
      className="button ticker-button"
      title={ticker.name ?? undefined}
      data-symbol={ticker.symbol}
      aria-pressed={ticker.symbol === selected}
      onClick={() => onSelect(ticker.symbol)}
    >
      <strong>{ticker.symbol}</strong> {ticker.change !== null && <Change rate={ticker.change} />}
    </button>
  );
  return (
    <InSidebar>
      <hr />
      <div className="stack">
        <Section title={`My tickers (${owned.length})`}>
          {owned.map(ticker => (
            <div key={ticker.symbol} className="ticker-row">
              {button(ticker)}
            </div>
          ))}
          {!owned.length && <p className="caption">No stocks owned yet.</p>}
          <Link className="link-with-icon" to="/">
            <Icon name="edit" />
            Record purchases and sales
          </Link>
        </Section>
        <Section title={`Observation (${observed.length})`}>
          {observed.map(ticker => (
            <div key={ticker.symbol} className="ticker-row">
              {button(ticker)}
              <Remove ticker={ticker} onRemove={onRemove} />
            </div>
          ))}
          {problem && <Message kind="error">{problem}</Message>}
          <AddTicker onAdded={onSelect} />
        </Section>
      </div>
    </InSidebar>
  );
}

function Remove({ticker, onRemove}: {ticker: Ticker; onRemove: Props['onRemove']}) {
  const {symbol, transactions} = ticker;
  const dialog = useRef<HTMLDialogElement>(null);
  const [removing, setRemoving] = useState(false);

  async function remove() {
    setRemoving(true);
    dialog.current?.close();
    await onRemove(ticker).catch(() => setRemoving(false)); // the list says why
  }

  return (
    <>
      <button
        type="button"
        className="button remove-button"
        aria-label={`Stop following ${symbol}`}
        title={`Stop following ${symbol}`}
        disabled={removing}
        onClick={() => (transactions ? dialog.current!.showModal() : remove())}
      >
        <Icon name="close" />
      </button>
      <dialog ref={dialog} role="alertdialog" aria-label={`Stop following ${symbol}`}>
        <div className="stack">
          <p>
            {`Stop following ${symbol} and delete its ${transactions} transaction${transactions === 1 ? '' : 's'}? ` +
              "This can't be undone."}
          </p>
          <div className="row">
            <button type="button" className="button primary" onClick={remove}>
              Delete {symbol}
            </button>
            <button type="button" className="button" onClick={() => dialog.current!.close()}>
              Cancel
            </button>
          </div>
        </div>
      </dialog>
    </>
  );
}

function AddTicker({onAdded}: {onAdded: (symbol: string) => void}) {
  const [text, setText] = useState('');
  const add = useChange((symbol: string) => request('post', '/api/watchlist', {body: {symbol}}));
  const symbol = text.trim().toUpperCase();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!symbol || add.isPending) return;
    const added = await add.mutateAsync(symbol).catch(() => null); // shown below
    if (!added) return;
    setText('');
    onAdded(added.symbol);
  }

  return (
    <form className="stack" onSubmit={submit}>
      <div className="field">
        <div className="field-label">
          <label htmlFor="new-ticker">Add a ticker</label>
          <Help>Madrid-listed stocks end in .MC, e.g. TEF.MC. Crypto looks like BTC-EUR.</Help>
        </div>
        <input
          id="new-ticker"
          value={text}
          onChange={event => setText(event.target.value)}
          autoComplete="off"
          placeholder="Any Yahoo Finance symbol, e.g. AAPL"
        />
      </div>
      <div>
        <button type="submit" className="button" disabled={add.isPending}>
          Add to observation
        </button>
      </div>
      {add.isPending && (
        <p className="caption" role="status">
          Loading {add.variables}…
        </p>
      )}
      {add.isError && <Message kind="error">{add.error.message}</Message>}
    </form>
  );
}

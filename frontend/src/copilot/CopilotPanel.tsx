import {type KeyboardEvent, type SyntheticEvent, useEffect, useRef, useState, useSyncExternalStore} from 'react';
import {useLocation} from 'react-router';
import {shownTicker} from '../addresses';
import {queryClient, watchlistQuery} from '../api/queries';
import {Icon} from '../components/Icon';
import {Message} from '../components/Message';
import {ConfirmationCard} from './ConfirmationCard';
import {Conversation, type Entry, isChanging, isWaiting, type View} from './conversation';

const LONGEST_QUESTION = 4000;
const PAGES: Record<string, View['page']> = {'/stock': 'tickers', '/alerts': 'alerts', '/profile': 'profile'};
const SYMBOL = /^(?=.*[A-Z0-9])[A-Z0-9.=^&-]{1,30}$/; // those the Copilot accepts

interface Props {
  open: boolean;
  configured: boolean;
  onClose: () => void;
}

/** It is always there, so that the conversation goes on while it is closed. */
export function CopilotPanel({open, configured, onClose}: Props) {
  const [conversation] = useState(() => new Conversation());
  useEffect(() => () => conversation.close(), [conversation]);
  const close = useRef<HTMLButtonElement>(null);
  const question = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (open) (question.current ?? close.current)?.focus();
  }, [open]);
  useEscape(open, onClose);

  return (
    <section className="copilot" aria-label="Copilot" hidden={!open}>
      <div className="copilot-title">
        <h2>Copilot</h2>
        <button ref={close} type="button" className="button plain" aria-label="Close Copilot" onClick={onClose}>
          <Icon name="close" />
        </button>
      </div>
      {configured ? <Chat conversation={conversation} question={question} /> : <NotConfigured />}
      <p className="caption notice">
        Your questions, and the portfolio data needed to answer them, go to OpenRouter and the AI provider it chooses,
        which may keep them or train on them. Your name and email aren't sent. Answers can be wrong and aren't
        investment advice.
      </p>
    </section>
  );
}

/** Wherever the focus is, as the button that had it may be gone. A dialog of the page closes first. */
function useEscape(active: boolean, action: () => void) {
  useEffect(() => {
    if (!active) return;
    function listen(event: globalThis.KeyboardEvent) {
      if (event.key === 'Escape' && !document.querySelector('dialog[open]')) action();
    }
    document.addEventListener('keydown', listen);
    return () => document.removeEventListener('keydown', listen);
  }, [active, action]);
}

function NotConfigured() {
  return (
    <div className="conversation">
      <Message kind="warning">
        {"The Copilot isn't configured: it needs a key of OpenRouter. Put it in `.env` as `OPENROUTER_API_KEY`, " +
          'restart the app and reload this page.'}
      </Message>
    </div>
  );
}

interface ChatProps {
  conversation: Conversation;
  question: React.RefObject<HTMLTextAreaElement | null>;
}

function Chat({conversation, question}: ChatProps) {
  const state = useSyncExternalStore(conversation.subscribe, conversation.current);
  const {entries, busy, canRetry} = state;
  const [text, setText] = useState('');
  const view = useView();
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => {
    log.current?.scrollTo(0, log.current.scrollHeight);
  }, [entries, busy]);

  function send(event: SyntheticEvent) {
    event.preventDefault();
    if (busy || !text.trim()) return;
    conversation.ask(text.trim(), view());
    setText('');
  }

  function sendWithEnter(event: KeyboardEvent) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) send(event);
  }

  function andFocus(action: () => void) {
    action();
    question.current?.focus(); // the button that was pressed goes away
  }

  return (
    <>
      <div ref={log} className="conversation" role="log" aria-label="Conversation">
        {!entries.length && (
          <p className="caption">
            Ask about your portfolio or your tickers, such as “How has my portfolio evolved in the last month?”
          </p>
        )}
        {entries.map(entry => (
          <Shown
            key={entry.id}
            entry={entry}
            onConfirm={() => andFocus(() => conversation.confirm())}
            onCancel={() => andFocus(() => conversation.cancel())}
          />
        ))}
        {busy && !isWaiting(state) && <p className="caption">Working on it…</p>}
      </div>
      <form className="question-form" onSubmit={send}>
        <textarea
          ref={question}
          aria-label="Question"
          placeholder="Ask the Copilot"
          maxLength={LONGEST_QUESTION}
          value={text}
          onChange={event => setText(event.target.value)}
          onKeyDown={sendWithEnter}
        />
        <div className="actions">
          <button type="submit" className="button primary" disabled={busy || !text.trim()}>
            Send
          </button>
          {busy && (
            <button
              type="button"
              className="button"
              disabled={isChanging(state)}
              onClick={() => andFocus(() => conversation.stop())}
            >
              Stop
            </button>
          )}
          {canRetry && (
            <button type="button" className="button" onClick={() => andFocus(() => conversation.retry())}>
              Try again
            </button>
          )}
        </div>
      </form>
    </>
  );
}

const MARKS = {running: ['…', 'muted'], done: ['✓', 'green'], failed: ['✗', 'red']} as const;

interface ShownProps {
  entry: Entry;
  onConfirm: () => void;
  onCancel: () => void;
}

/** The texts of the model are shown as they are, without giving a meaning to any of it. */
function Shown({entry, onConfirm, onCancel}: ShownProps) {
  switch (entry.kind) {
    case 'question':
    case 'answer':
      return <p className={entry.kind}>{entry.text}</p>;
    case 'note':
      return <p className="caption">{entry.text}</p>;
    case 'problem':
      return <Message kind="error">{entry.text}</Message>;
    case 'proposal':
      return <ConfirmationCard entry={entry} onConfirm={onConfirm} onCancel={onCancel} />;
    case 'tool': {
      const [mark, color] = MARKS[entry.state];
      return (
        <p className="caption tool-used">
          <span className={color}>{mark}</span>
          {entry.state === 'failed' ? `${entry.label} (failed)` : entry.label}
        </p>
      );
    }
  }
}

/** Reads what the customer is looking at, so that "this ticker" means something. */
function useView() {
  const {pathname, search} = useLocation();
  return (): View => {
    const page = PAGES[pathname] ?? 'portfolio';
    if (page !== 'tickers') return {page};
    const followed = queryClient.getQueryData(watchlistQuery.queryKey) ?? [];
    const symbol = shownTicker(followed, new URLSearchParams(search).get('symbol'))?.symbol;
    return symbol && SYMBOL.test(symbol) ? {page, symbol} : {page};
  };
}

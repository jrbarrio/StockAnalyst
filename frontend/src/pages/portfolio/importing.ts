/** The import of a file: checking it, downloading the tickers it needs and recording it. It goes on while the customer
 * is on other pages, and forgets the file when the page is reloaded. */
import {ApiError, request, type Schemas, stopsThePage} from '../../api/client';
import {makeChange, noticeError} from '../../api/queries';

export type Preview = Schemas['ImportPreview'];

const LARGEST_FILE = 5 * 1024 * 1024; // bytes; the API also checks it, in files.py

interface ChosenFile {
  name: string;
  content: Blob;
}

interface Notice {
  kind: 'warning' | 'error';
  text: string;
}

export type State =
  | {step: 'closed'}
  | {step: 'choosing'; notice?: Notice}
  | {step: 'chosen'; file: ChosenFile; notice?: Notice}
  | {step: 'checking'; file: ChosenFile}
  | {step: 'downloading'; file: ChosenFile; symbol: string; number: number; total: number}
  | {step: 'paused'; file: ChosenFile; notice: Notice}
  | {step: 'preview'; file: ChosenFile; preview: Preview; unknown: Preview['missing']; notice?: Notice}
  | {step: 'saving'; file: ChosenFile; preview: Preview}
  | {step: 'done'; imported: Schemas['Imported']};

const CHANGED: Notice = {
  kind: 'warning',
  text: 'Your portfolio has changed since the file was checked, so nothing was imported. This is what it would do now.',
};
const UNCERTAIN: Notice = {
  kind: 'warning',
  text: 'It is not known whether the file was imported. Check it again: what was recorded will appear as already recorded.',
};

class Importing {
  private state: State = {step: 'closed'};
  private readonly listeners = new Set<() => void>();
  private running = new AbortController(); // aborted when its answers no longer matter
  private asked = new Set<string>(); // the tickers and rates already asked for, also those that Yahoo doesn't have

  readonly subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  };

  readonly current = () => this.state;

  open() {
    if (this.state.step === 'closed') this.show({step: 'choosing'});
  }

  /** Forgets the file. */
  close() {
    this.start();
    this.show({step: 'closed'});
  }

  async choose(chosen: File) {
    if (this.state.step === 'saving') return;
    const signal = this.start();
    if (chosen.size > LARGEST_FILE) {
      const text = 'The file is larger than 5 MB. Divide it into several files, and import the oldest rows first.';
      return this.show({step: 'choosing', notice: {kind: 'error', text}});
    }
    try {
      // Kept in memory: what is confirmed has to be what was checked, even if the file is saved again meanwhile.
      const file = {name: chosen.name, content: new Blob([await chosen.arrayBuffer()])};
      if (!signal.aborted) await this.check(file, signal);
    } catch {
      if (signal.aborted) return;
      this.show({step: 'choosing', notice: {kind: 'error', text: "The file couldn't be read. Choose it again."}});
    }
  }

  /** Checks the chosen file from the start, also asking again for the tickers that Yahoo didn't know. */
  async checkAgain() {
    if (this.state.step !== 'chosen') return;
    const {file} = this.state;
    await this.check(file, this.start());
  }

  /** Goes on with the tickers that are left. */
  async retry() {
    if (this.state.step !== 'paused') return;
    this.running = new AbortController();
    await this.check(this.state.file, this.running.signal);
  }

  stop() {
    if (this.state.step !== 'checking' && this.state.step !== 'downloading') return;
    const {file} = this.state;
    this.start();
    this.show({step: 'chosen', file});
  }

  async confirm() {
    if (this.state.step !== 'preview' || !this.state.preview.agreed) return;
    const {file, preview} = this.state;
    const agreed = this.state.preview.agreed;
    const signal = this.start();
    this.show({step: 'saving', file, preview});
    try {
      const imported = await makeChange(() => request('post', '/api/imports', {query: {agreed}, body: file.content}));
      if (!signal.aborted) this.show({step: 'done', imported});
    } catch (error) {
      if (signal.aborted) return;
      if (codeOf(error) === 'import_changed') await this.check(file, signal, CHANGED);
      else if (forgets(error)) this.close();
      else if (codeOf(error) === 'file_rejected') this.show({step: 'choosing', notice: problem(error)});
      else if (codeOf(error) === 'imports_busy') this.show({step: 'chosen', file, notice: problem(error)});
      else this.show({step: 'chosen', file, notice: UNCERTAIN});
    }
  }

  /** Checks the file, downloads what it lacks and checks it again, until there is a preview or something fails. */
  private async check(file: ChosenFile, signal: AbortSignal, notice?: Notice) {
    this.show({step: 'checking', file});
    try {
      let preview = await request('post', '/api/imports/check', {body: file.content}, signal);
      const needed = [...preview.missing.map(({symbol}) => symbol), ...preview.missing_rates];
      const left = needed.filter(symbol => !this.asked.has(symbol));
      if (left.length && !preview.problems.length && !signal.aborted) {
        await this.download(left, new Set(preview.missing_rates), file, signal);
        if (signal.aborted) return;
        this.show({step: 'checking', file});
        preview = await request('post', '/api/imports/check', {body: file.content}, signal);
      }
      if (signal.aborted) return;
      const unknown = preview.missing.filter(({symbol}) => this.asked.has(symbol));
      this.show({step: 'preview', file, preview, unknown, notice});
    } catch (error) {
      if (signal.aborted) return;
      noticeError(error as Error);
      if (forgets(error)) this.close();
      else if (codeOf(error) === 'file_rejected') this.show({step: 'choosing', notice: problem(error)});
      else if (this.state.step === 'downloading') this.show({step: 'paused', file, notice: problem(error)});
      else this.show({step: 'chosen', file, notice: problem(error)});
    }
  }

  private async download(symbols: string[], rates: Set<string>, file: ChosenFile, signal: AbortSignal) {
    for (const [index, symbol] of symbols.entries()) {
      this.show({step: 'downloading', file, symbol, number: index + 1, total: symbols.length});
      try {
        await request('post', '/api/imports/tickers', {body: {symbol}}, signal);
      } catch (error) {
        const goesOn = codeOf(error) === 'ticker_not_found' || (rates.has(symbol) && !concernsThePage(error));
        if (!goesOn) throw error; // without a rate the file can be imported, and the preview says so
      }
      if (signal.aborted) return;
      this.asked.add(symbol);
    }
  }

  /** Answers to anything earlier are ignored from now on. */
  private start() {
    this.running.abort();
    this.running = new AbortController();
    this.asked = new Set();
    return this.running.signal;
  }

  private show(state: State) {
    this.state = state;
    this.listeners.forEach(notify => notify());
  }
}

export const importing = new Importing();

function codeOf(error: unknown) {
  return error instanceof ApiError ? error.code : undefined;
}

/** Whether the page is no longer that of the customer who chose the file. */
function forgets(error: unknown) {
  return ['customer_changed', 'not_signed_in'].includes(codeOf(error) ?? '');
}

function concernsThePage(error: unknown) {
  return forgets(error) || (error instanceof ApiError && stopsThePage(error));
}

function problem(error: unknown): Notice {
  return {kind: 'error', text: error instanceof ApiError ? error.message : 'Something went wrong.'};
}

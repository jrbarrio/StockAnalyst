/** A conversation with the Copilot. It asks the API for each step, uses the tools that the step wants and sends their
 * results, until there is an answer. */
import {ApiError, request, type Schemas, stopsThePage, textOf} from '../api/client';
import {noticeError} from '../api/queries';
import {currentLanguage} from '../language';
import {forTheModel, nameOf, prepare, type Proposal} from './changes';
import {type ConfirmedUse, labelOf, needsConfirmation, read, type ReadingUse} from './tools';
import {inEnglish, type Text} from '../texts';

type Message = Schemas['Conversation']['messages'][number];
type Call = Schemas['CheckedCall'];
export type View = Pick<Schemas['Conversation'], 'page' | 'symbol'>;

export type Entry = {id: number} & (
  | {kind: 'question' | 'answer'; text: string} // as they were written
  | {kind: 'problem' | 'note'; text: Text}
  | {kind: 'tool'; label: Text; state: 'running' | 'done' | 'failed'}
  | {
      kind: 'proposal';
      proposal: Proposal;
      state: 'waiting' | 'sending' | 'done' | 'cancelled' | 'failed';
      settling?: boolean; // its buttons can't be pressed yet
      problem?: Text; // why it failed, also while it waits to be confirmed again
      remark?: Text | null;
    }
);
export type ProposalEntry = Extract<Entry, {kind: 'proposal'}>;
type Content<E = Entry> = E extends Entry ? Omit<E, 'id'> : never;

export interface State {
  entries: Entry[];
  busy: boolean;
  canRetry: boolean; // the last request to the model, which failed
}

// After any other error the same request would fail again, at least until somebody solves it.
const PASSING = ['copilot_limit', 'copilot_unavailable', 'internal', 'unreachable', 'storage_unavailable'];
// For what changes nothing: after any other error, repeating it would fail again.
const WORTH_REPEATING = ['files_busy', 'unreachable', 'storage_unavailable'];
const DOUBLE_CLICK = 500; // milliseconds
const MOST_STEPS = 8; // requests to the model for a question
const LONGEST_PAST = 60_000; // characters of earlier questions and answers
const LONGEST_PENDING = 230_000; // the last question and what was looked up for it
const LONGEST_CONVERSATION = 300_000; // what the API accepts

export class Conversation {
  private state: State = {entries: [], busy: false, canRetry: false};
  private readonly listeners = new Set<() => void>();
  private past: Message[] = []; // the earlier questions, with only their answers
  private pending: Message[] = []; // the last question, with the tools used for it
  private confirmed: string[] = []; // what was done for the last question, or may have been
  private view: View = {page: 'portfolio'};
  private steps = 0;
  private pressed = false; // a card of the last question
  private asking = false;
  private running = new AbortController();
  private decide: (confirmed: boolean) => void = () => {};

  readonly subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  };

  readonly current = () => this.state;

  ask(question: string, view: View) {
    if (this.state.busy) return;
    if (this.confirmed.length) this.remember(`I didn't finish answering. ${this.confirmed.join(' ')}`);
    this.view = view;
    this.pending = [{role: 'user', text: question}];
    this.steps = 0;
    this.pressed = false;
    this.add({kind: 'question', text: question});
    void this.run();
  }

  /** Repeats the request that failed, without using again the tools already used. */
  retry() {
    if (!this.state.canRetry) return;
    this.update({entries: this.state.entries.slice(0, -1)}); // the problem
    void this.run();
  }

  /** The answer to the card that is waiting for one. */
  confirm() {
    this.decide(true);
  }

  cancel() {
    this.decide(false);
  }

  /** Not while a change is being sent: nobody would know whether it was made. */
  stop() {
    if (!this.state.busy || isChanging(this.state)) return;
    this.running.abort();
    this.decide(false);
    this.update({entries: this.state.entries.map(stopped)});
    this.end({kind: 'note', text: texts => texts.copilot.stopped});
  }

  /** When nobody will see the rest. */
  close() {
    this.running.abort();
  }

  private async run() {
    const {signal} = (this.running = new AbortController());
    this.update({busy: true, canRetry: false});
    try {
      await this.answer(signal);
    } catch (error) {
      if (signal.aborted) return;
      const passing = error instanceof ApiError && PASSING.includes(error.code);
      this.end({kind: 'problem', text: textOf(error)}, this.asking && passing);
    }
  }

  private async answer(signal: AbortSignal) {
    while (this.steps < MOST_STEPS) {
      if (lengthOf([...this.past, ...this.pending]) > LONGEST_CONVERSATION) {
        return this.end({kind: 'problem', text: texts => texts.copilot.tooMuchData});
      }
      const {text, calls} = await this.nextStep(signal);
      if (signal.aborted) return;
      this.steps += 1;
      if (!calls.length) return this.finish(text);
      if (this.steps === MOST_STEPS) break; // nobody would read the results
      this.pending.push({
        role: 'assistant',
        text,
        calls: calls.map(({id, name, arguments: written}) => ({id, name, arguments: written})),
      });
      for (const call of calls) {
        const result = await this.use(call, signal);
        if (signal.aborted) return;
        this.pending.push({role: 'tool', call_id: call.id, text: result});
      }
    }
    this.end({kind: 'problem', text: texts => texts.copilot.tooManySteps});
  }

  private async nextStep(signal: AbortSignal) {
    this.asking = true;
    try {
      const messages = [...this.past, ...this.pending];
      const step = await request(
        'post',
        '/api/copilot',
        {body: {messages, ...this.view, language: currentLanguage()}},
        signal,
      );
      this.asking = false;
      return step;
    } catch (error) {
      if (!signal.aborted) noticeError(error as Error);
      throw error;
    }
  }

  /** What to tell the model about a tool it wants to use, after using it. */
  private async use({name, use, problem}: Call, signal: AbortSignal) {
    if (!use) {
      this.add({kind: 'tool', label: () => name, state: 'failed'});
      return problem ?? 'It could not be used.';
    }
    return needsConfirmation(use) ? this.propose(use, signal) : this.look(use, signal);
  }

  private async look(use: ReadingUse, signal: AbortSignal) {
    const id = this.add({kind: 'tool', label: labelOf(use), state: 'running'});
    try {
      const result = await read(use);
      if (!signal.aborted) this.change(id, {state: 'done'});
      return this.fitting(result);
    } catch (error) {
      this.change(id, {state: 'failed'});
      return refusal(error);
    }
  }

  private async propose(use: ConfirmedUse, signal: AbortSignal) {
    let proposal;
    try {
      proposal = await prepare(use);
    } catch (error) {
      if (!signal.aborted) this.add({kind: 'tool', label: nameOf(use), state: 'failed'});
      return refusal(error);
    }
    if (signal.aborted) return '';
    if (typeof proposal === 'function') {
      this.add({kind: 'tool', label: nameOf(use), state: 'failed'});
      return inEnglish(proposal);
    }
    const id = this.add({kind: 'proposal', proposal, state: 'waiting'});
    return this.askAndCarryOut(id, use, proposal, signal);
  }

  /** Waits for the customer's answer, and does what they confirm. */
  private async askAndCarryOut(
    id: number,
    use: ConfirmedUse,
    proposal: Proposal,
    signal: AbortSignal,
  ): Promise<string> {
    if (!(await this.decision(id))) return forTheModel(proposal).declined;
    return this.carryOut(id, use, proposal, signal);
  }

  /** Does what the customer has confirmed. */
  private async carryOut(id: number, use: ConfirmedUse, proposal: Proposal, signal: AbortSignal): Promise<string> {
    let sent = false;
    try {
      const obstacle = await proposal.obstacle?.();
      if (obstacle) throw new ApiError('invalid_input', obstacle);
      sent = true;
      const result = await proposal.send(signal);
      if (signal.aborted) return '';
      this.change(id, {state: 'done'});
      void this.addRemark(id, proposal);
      this.confirmed.push(`${forTheModel(proposal).remembered} ${JSON.stringify(use)}.`);
      return `Done. ${forTheModel(proposal).confirmed}${result ? ` ${JSON.stringify(result)}` : ''}`;
    } catch (error) {
      if (signal.aborted) return '';
      if (!proposal.changesData && isWorthRepeating(error)) {
        this.change(id, {state: 'waiting', problem: error.text});
        return this.askAndCarryOut(id, use, proposal, signal);
      }
      const unclear = proposal.changesData && sent && mayHaveBeenMade(error);
      const problem: Text = unclear ? texts => texts.copilot.unknownResult : textOf(error);
      this.change(id, {state: 'failed', problem});
      if (!unclear) return refusal(error);
      this.confirmed.push(`The customer confirmed this change, but it may or may not be made: ${JSON.stringify(use)}.`);
      throw new ApiError('internal', texts => texts.copilot.stoppedByChange);
    }
  }

  /** The change is made: if this can't be known, there is just nothing else to say, and nothing waits for it. */
  private async addRemark(id: number, proposal: Proposal) {
    try {
      this.change(id, {remark: await proposal.remark?.()});
    } catch {
      // The page has already noticed the error, if it stops it.
    }
  }

  /** Whether the customer confirms it. Only the first answer counts, so a double click sends it once. */
  private decision(id: number) {
    if (this.pressed) this.settle(id);
    return new Promise<boolean>(resolve => {
      this.decide = confirmed => {
        this.decide = () => {};
        this.pressed = true;
        this.change(id, {state: confirmed ? 'sending' : 'cancelled', problem: undefined});
        resolve(confirmed);
      };
    });
  }

  /** What a press brings, another card or the same one again, can come up under the pointer: the second click of a double
   * one would confirm what nobody has read. */
  private settle(id: number) {
    this.change(id, {settling: true});
    setTimeout(() => this.change(id, {settling: false}), DOUBLE_CLICK);
  }

  /** Only for what is looked up: the model always has to know what happened with a change. */
  private fitting(result: string) {
    const fits = lengthOf(this.pending) + result.length <= LONGEST_PENDING;
    return fits ? result : 'There is no room for more data. Answer with what you have.';
  }

  private finish(text: string) {
    this.remember(text);
    this.end({kind: 'answer', text});
  }

  /** Keeps the last question for the next ones, with only this answer. */
  private remember(answer: string) {
    this.past.push(this.pending[0]!, {role: 'assistant', text: answer, calls: []});
    while (lengthOf(this.past) > LONGEST_PAST) this.past.splice(0, 2);
    this.confirmed = [];
  }

  private end(entry: Content, canRetry = false) {
    this.add(entry);
    this.update({busy: false, canRetry});
  }

  private add(content: Content) {
    const id = (this.state.entries.at(-1)?.id ?? 0) + 1;
    this.update({entries: [...this.state.entries, {...content, id}]});
    return id;
  }

  private change(id: number, changes: object) {
    this.update({entries: this.state.entries.map(entry => (entry.id === id ? {...entry, ...changes} : entry))});
  }

  private update(changes: Partial<State>) {
    this.state = {...this.state, ...changes};
    this.listeners.forEach(notify => notify());
  }
}

function isWorthRepeating(error: unknown): error is ApiError {
  return error instanceof ApiError && WORTH_REPEATING.includes(error.code);
}

/** Whether the change could have been made even though it failed. */
function mayHaveBeenMade(error: unknown) {
  return !(error instanceof ApiError) || ['unreachable', 'internal', 'storage_unavailable'].includes(error.code);
}

export function isWaiting({entries}: State) {
  return entries.some(entry => entry.kind === 'proposal' && entry.state === 'waiting');
}

export function isChanging({entries}: State) {
  return entries.some(entry => entry.kind === 'proposal' && entry.state === 'sending' && entry.proposal.changesData);
}

/** What is left of an entry after Stop. */
function stopped(entry: Entry): Entry {
  if (entry.kind === 'tool' && entry.state === 'running') return {...entry, state: 'failed'};
  if (entry.kind === 'proposal' && entry.state === 'sending') return {...entry, state: 'cancelled'};
  return entry;
}

/** The message of an error that the model can do something about. The rest end the conversation. */
function refusal(error: unknown) {
  if (error instanceof ApiError && !stopsThePage(error) && error.code !== 'not_signed_in') {
    return `It failed: ${inEnglish(error.text)}`;
  }
  throw error;
}

function lengthOf(messages: Message[]) {
  const written = (message: Message) => ('calls' in message ? (message.calls ?? []) : []);
  return messages.reduce(
    (total, message) =>
      written(message).reduce((sum, call) => sum + call.arguments.length, total + message.text.length),
    0,
  );
}

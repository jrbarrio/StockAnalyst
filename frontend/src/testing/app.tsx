/** The whole client over a stand-in for the API. */
import {QueryClientProvider} from '@tanstack/react-query';
import {render} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter} from 'react-router';
import {vi} from 'vitest';
import {queryClient} from '../api/queries';
import {App} from '../App';
import {answers} from './data';

interface Request {
  method: string;
  address: string;
  body: unknown;
}

/** An answer with a status other than 200. With `message`, that is what the page shows of it: one of the reasons takes its
 * sentence from the server, and serves for any. */
export class Failure {
  readonly content: unknown;

  constructor(
    readonly status: number,
    content: {code: string; message: string} | null,
  ) {
    this.content = content && problem(content.code, content.message);
  }
}

export function problem(code: string, message: string) {
  return {code, reason: 'not_accepted', values: {detail: message.replace(/\.$/, '')}};
}

/** An answer with a file to download. */
export class Attachment {
  constructor(
    readonly name: string,
    readonly content: string,
  ) {}
}

type Answers = Record<string, unknown>;

/** Answers each request with the value for its method and address, without the parameters, or with what it returns if it is
 * a function. Returns the requests made. */
export function serve(changes: Answers = {}) {
  const requests: Request[] = [];
  const all: Answers = {...answers, ...changes};
  vi.stubGlobal('fetch', async (address: string, {method, body}: {method: string; body?: string | Blob}) => {
    requests.push({method, address, body: typeof body === 'string' ? JSON.parse(body) : body});
    const key = `${method} ${decodeURIComponent(address.split('?')[0]!)}`;
    if (!(key in all)) return Response.json(problem('not_found', `Unexpected request: ${key}`), {status: 404});
    const value = all[key];
    const answer = await (typeof value === 'function' ? value(requests.at(-1)) : value);
    if (answer instanceof Response) return answer;
    if (answer === undefined) return new Response(null, {status: 204});
    if (answer instanceof Attachment)
      return new Response(answer.content, {headers: {'Content-Disposition': `attachment; filename="${answer.name}"`}});
    if (answer instanceof Failure) return Response.json(answer.content, {status: answer.status});
    return Response.json(answer);
  });
  return requests;
}

export function openApp(address = '/', changes: Answers = {}) {
  const requests = serve(changes);
  const {unmount} = render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[address]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return {requests, unmount, user: userEvent.setup()};
}

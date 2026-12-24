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

/** An answer with a status other than 200. */
export class Failure {
  constructor(
    readonly status: number,
    readonly content: unknown,
  ) {}
}

type Answers = Record<string, unknown>;

/** Answers each request with the value for its method and address, without the parameters. Returns the requests made. */
export function serve(changes: Answers = {}) {
  const requests: Request[] = [];
  const all: Answers = {...answers, ...changes};
  vi.stubGlobal('fetch', async (address: string, {method, body}: {method: string; body?: string}) => {
    requests.push({method, address, body: body === undefined ? undefined : JSON.parse(body)});
    const key = `${method} ${decodeURIComponent(address.split('?')[0]!)}`;
    if (!(key in all)) return Response.json({code: 'not_found', message: `Unexpected request: ${key}`}, {status: 404});
    const answer = all[key];
    if (answer === undefined) return new Response(null, {status: 204});
    if (answer instanceof Failure) return Response.json(answer.content, {status: answer.status});
    return Response.json(answer);
  });
  return requests;
}

export function openApp(address = '/', changes: Answers = {}) {
  const requests = serve(changes);
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[address]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return {requests, user: userEvent.setup()};
}

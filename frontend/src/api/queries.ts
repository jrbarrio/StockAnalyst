/** What the pages ask for, and for how long each answer is good. */
import {MutationCache, QueryCache, QueryClient, queryOptions, useMutation} from '@tanstack/react-query';
import {ApiError, request} from './client';
import {setOutage} from './outage';

export const queryClient = new QueryClient({
  queryCache: new QueryCache({onError: noticeError}),
  mutationCache: new MutationCache({onError: noticeError}),
  defaultOptions: {queries: {retry: false, refetchOnWindowFocus: false}},
});

/** Errors that concern the whole page, whatever part of it asked. */
function noticeError(error: Error) {
  if (!(error instanceof ApiError)) return;
  if (error.code === 'storage_unavailable' || error.code === 'unreachable') setOutage(error.message);
  if (error.code === 'not_signed_in') void queryClient.invalidateQueries({queryKey: sessionQuery.queryKey});
}

export const sessionQuery = queryOptions({
  queryKey: ['session'], queryFn: () => request('get', '/api/session', {}), staleTime: Infinity,
});

export const alertsQuery = queryOptions({queryKey: ['alerts'], queryFn: () => request('get', '/api/alerts', {})});

/** A change to the customer's data. Whatever the pages keep may be wrong after it. */
export function useChange<Input, Output>(change: (input: Input) => Promise<Output>) {
  return useMutation({
    mutationFn: change,
    onSuccess: () => {
      queryClient.removeQueries({type: 'inactive'});
      return queryClient.invalidateQueries();
    },
  });
}

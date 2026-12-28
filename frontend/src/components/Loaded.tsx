import type {UseQueryResult} from '@tanstack/react-query';
import type {ReactNode} from 'react';
import {Message} from './Message';
import {textOf} from '../api/client';
import {t} from '../texts';

interface Props<T> {
  query: UseQueryResult<T>;
  waiting?: string;
  children: (data: T) => ReactNode;
}

/** What needs an answer from the API: says that it is waiting, or why it can't be shown. */
export function Loaded<T>({query, waiting = t().common.loading, children}: Props<T>) {
  if (query.isPending)
    return (
      <p className="caption loading" role="status">
        {waiting}
      </p>
    );
  if (query.isError) return <Message kind="error">{textOf(query.error)(t())}</Message>;
  return children(query.data);
}

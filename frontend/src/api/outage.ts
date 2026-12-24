/** The message that replaces the whole page while the database, or the app itself, can't be reached. */
import {useSyncExternalStore} from 'react';

let message: string | null = null;
const listeners = new Set<() => void>();

export function setOutage(value: string | null) {
  message = value;
  listeners.forEach(notify => notify());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export function useOutage() {
  return useSyncExternalStore(subscribe, () => message);
}

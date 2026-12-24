import {useState} from 'react';

const remembered = new Map<string, unknown>();

/** Like useState, but the value is still there when the component comes back, until the page is reloaded. */
export function useRemembered<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(remembered.has(key) ? (remembered.get(key) as T) : initial);
  function remember(next: T) {
    remembered.set(key, next);
    setValue(next);
  }
  return [value, remember] as const;
}

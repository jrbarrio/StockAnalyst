import {type KeyboardEvent, type ReactNode, useId, useState} from 'react';

interface Props<T extends string> {
  tabs: Record<T, () => ReactNode>;
  titles: Record<T, string>;
  active: T;
  onChange: (tab: T) => void;
}

/** Each tab is drawn when it is first opened, and stays as it was left after that. */
export function Tabs<T extends string>({tabs, titles, active, onChange}: Props<T>) {
  const id = useId(),
    names = Object.keys(tabs) as T[];
  const [opened, setOpened] = useState([active]);
  if (!opened.includes(active)) setOpened([...opened, active]);

  function move(event: KeyboardEvent<HTMLButtonElement>) {
    const step = {ArrowRight: 1, ArrowLeft: -1}[event.key];
    if (!step) return;
    const next = (names.indexOf(active) + step + names.length) % names.length;
    onChange(names[next]!);
    (event.currentTarget.parentElement!.children[next] as HTMLElement).focus();
  }

  return (
    <div>
      <div className="tabs" role="tablist">
        {names.map(name => (
          <button
            key={name}
            type="button"
            role="tab"
            id={`${id}-${name}`}
            aria-selected={name === active}
            aria-controls={`${id}-${name}-panel`}
            tabIndex={name === active ? 0 : -1}
            onClick={() => onChange(name)}
            onKeyDown={move}
          >
            {titles[name]}
          </button>
        ))}
      </div>
      {names
        .filter(name => opened.includes(name))
        .map(name => (
          <div
            key={name}
            role="tabpanel"
            id={`${id}-${name}-panel`}
            aria-labelledby={`${id}-${name}`}
            className="stack"
            hidden={name !== active}
          >
            {tabs[name]!()}
          </div>
        ))}
    </div>
  );
}

const SHAPES = {
  portfolio: 'M12 3a9 9 0 1 0 9 9h-6a3 3 0 1 1-3-3zM15 3.6V9h5.4A9 9 0 0 0 15 3.6z',
  tickers: 'M3 18l5-6 4 3 5-8 4 4M3 21h18',
  alerts: 'M6 17V11a6 6 0 1 1 12 0v6l1.5 2h-15zM10 21h4',
  profile: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 20c0-3.5 3.5-5 8-5s8 1.5 8 5z',
  help: 'M9.3 9.5a2.7 2.7 0 1 1 3.9 2.4c-.8.4-1.2.9-1.2 1.9M12 16.7v.1M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z',
  up: 'M12 19V5M6 11l6-6 6 6',
  down: 'M12 5v14M6 13l6 6 6-6',
  close: 'M6 6l12 12M18 6L6 18',
  menu: 'M4 7h16M4 12h16M4 17h16',
  copilot: 'M12 3l1.9 5.6 5.6 1.9-5.6 1.9L12 18l-1.9-5.6-5.6-1.9 5.6-1.9zM19 16v5M16.5 18.5h5',
  export: 'M12 4v11M7 10.5l5 5 5-5M4 20h16',
  language: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18',
  open: 'M5 9l7 7 7-7',
  check: 'M5 13l5 5 9-11',
  edit: 'M4 20h4L19 9l-4-4L4 16zM13 7l4 4',
};

export type IconName = keyof typeof SHAPES;

export function Icon({name, small = false}: {name: IconName; small?: boolean}) {
  return (
    <svg
      className={small ? 'icon small' : 'icon'}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={SHAPES[name]} />
    </svg>
  );
}

import {
  createContext,
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
} from 'react';
import {ignoreSecondClick} from './doubleClick';
import type {Placing} from './placing';
import {hasMovedOn} from './presses';

const Choose = createContext<(event: MouseEvent, action: () => void) => void>(() => {});

interface Props {
  label: ReactNode; // of the button
  name?: string; // of the button for screen readers, if the label isn't enough
  title: string; // of the list, for screen readers
  heading?: string; // above the options
  notice?: string; // below the options, or instead of them
  placing: Placing;
  disabled?: boolean;
  children: ReactNode;
}

/** A button that opens a list of options, each a MenuOption. Moving through them chooses nothing: in a menu of the browser,
 * the arrow keys would send a change for each one they pass through. */
export function Menu({label, name, title, heading, notice, placing, disabled = false, children}: Props) {
  const id = useId();
  const [open, setOpen] = useState(false);
  if (open && disabled) setOpen(false);
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const chosen = useRef(false);

  useEffect(() => {
    if (!open) return;
    const place = () => placing(button.current!, list.current!);
    list.current!.showPopover(); // above everything, so that nothing cuts it
    place();
    (optionsOf(list.current!)[0] ?? list.current!).focus({preventScroll: true});
    window.addEventListener('scroll', place, true);
    window.addEventListener('resize', place);
    return () => {
      window.removeEventListener('scroll', place, true);
      window.removeEventListener('resize', place);
    };
  }, [open, placing]);

  useEffect(() => {
    if (!open) return;
    placing(button.current!, list.current!); // its texts can have changed, and with them its size
    // The option that had the focus can have gone, and without it nothing would close the list.
    if (!list.current!.contains(document.activeElement)) list.current!.focus({preventScroll: true});
  });

  useEffect(() => {
    if (disabled || !chosen.current) return;
    chosen.current = false;
    // Being disabled took the focus from the button, and with it the place of who uses the keyboard.
    if (document.activeElement?.matches('body, :disabled') && !hasMovedOn())
      button.current!.focus({preventScroll: true}); // they can have scrolled without pressing anything
  }, [disabled]);

  function close() {
    setOpen(false);
    button.current!.focus({preventScroll: true});
  }

  function choose(event: MouseEvent, action: () => void) {
    ignoreSecondClick(event);
    chosen.current = true;
    close();
    action();
  }

  function press(event: KeyboardEvent) {
    // Held down, Enter would open the list and choose its first option.
    if (event.repeat && ['Enter', ' '].includes(event.key)) return event.preventDefault();
    if (!open) return;
    if (event.key === 'Escape') {
      event.stopPropagation(); // it closes the Copilot too
      close();
    }
    const step = {ArrowDown: 1, ArrowUp: -1}[event.key];
    if (!step) return;
    event.preventDefault(); // the page would scroll
    move(list.current!, step);
  }

  return (
    // eslint-disable-next-line jsx-a11y/no-static-element-interactions -- the keys and leaving it work from any of its buttons
    <span onKeyDown={press} onBlur={event => !event.currentTarget.contains(event.relatedTarget) && setOpen(false)}>
      <button
        ref={button}
        type="button"
        className="button"
        aria-label={name}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        disabled={disabled}
        onMouseDown={event => open && event.preventDefault()} // the list would lose the focus, and the click open it again
        onClick={() => (open ? close() : setOpen(true))}
      >
        {label}
      </button>
      {open && (
        <div
          ref={list}
          id={id}
          className="menu-list"
          popover="manual"
          role="group"
          aria-label={title}
          aria-describedby={
            [heading && `${id}-heading`, notice && `${id}-notice`].filter(Boolean).join(' ') || undefined
          }
          tabIndex={-1} // where buttons don't take the focus when clicked, it stays in the list
        >
          {heading && (
            <p id={`${id}-heading`} className="caption">
              {heading}
            </p>
          )}
          <Choose value={choose}>{children}</Choose>
          {notice && (
            <p id={`${id}-notice`} className="caption">
              {notice}
            </p>
          )}
        </div>
      )}
    </span>
  );
}

interface OptionProps {
  onChoose: () => void;
  current?: boolean;
  lang?: string;
  children: ReactNode;
}

export function MenuOption({onChoose, current = false, lang, children}: OptionProps) {
  const choose = useContext(Choose);
  return (
    <button
      type="button"
      className="button"
      lang={lang}
      aria-current={current || undefined}
      onClick={event => choose(event, onChoose)}
    >
      {children}
    </button>
  );
}

const optionsOf = (list: HTMLElement) => [...list.querySelectorAll('button')];

/** To the next option or the previous one, and from the last to the first. */
function move(list: HTMLElement, step: number) {
  const options = optionsOf(list);
  const at = options.findIndex(option => option === document.activeElement);
  const next = at < 0 && step < 0 ? options.length - 1 : (at + step + options.length) % options.length;
  options[next]?.focus();
}

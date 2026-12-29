import {useEffect, useId, useRef, useState} from 'react';
import type {Schemas} from '../../api/client';
import {placeBy} from '../../components/placing';
import {t} from '../../texts';

type Type = Schemas['NewTransaction']['type'];

interface Props {
  transaction: string; // what tells it apart, for screen readers
  recorded: Type;
  disabled: boolean;
  onChange: (type: Type) => void;
}

/** A button that opens the types into which a transaction can be changed. With a menu such as that of "Received as", the
 * arrow keys would send a change for each type they pass through. */
export function ChangeType({transaction, recorded, disabled, onChange}: Props) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const chosen = useRef(false);

  useEffect(() => {
    if (!open) return;
    const place = () => placeBy(button.current!, list.current!);
    list.current!.showPopover(); // above everything, so that the table doesn't cut it
    place();
    list.current!.querySelector('button')!.focus({preventScroll: true});
    window.addEventListener('scroll', place, true);
    window.addEventListener('resize', place);
    return () => {
      window.removeEventListener('scroll', place, true);
      window.removeEventListener('resize', place);
    };
  }, [open]);

  useEffect(() => {
    // Changed in another tab, the type that had the focus can have gone, and without it nothing would close the list.
    if (open && !list.current!.contains(document.activeElement)) list.current!.focus({preventScroll: true});
  }, [open, recorded]);

  useEffect(() => {
    if (disabled || !chosen.current) return;
    chosen.current = false;
    // Being disabled took the focus from the button, and with it the place of who uses the keyboard.
    if (document.activeElement?.matches('body, :disabled')) button.current!.focus();
  }, [disabled]);

  function close() {
    setOpen(false);
    button.current!.focus({preventScroll: true});
  }

  function choose(type: Type) {
    chosen.current = true;
    close();
    onChange(type);
  }

  return (
    // eslint-disable-next-line jsx-a11y/no-static-element-interactions -- Escape and leaving it close the list, from any of its buttons
    <span
      onKeyDown={event => open && event.key === 'Escape' && close()}
      onBlur={event => !event.currentTarget.contains(event.relatedTarget) && setOpen(false)}
    >
      <button
        ref={button}
        type="button"
        className="button"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        disabled={disabled}
        onMouseDown={event => open && event.preventDefault()} // the list would lose the focus, and the click open it again
        onClick={() => (open ? close() : setOpen(true))}
      >
        {t().history.changeType}
      </button>
      {open && !disabled && (
        <div
          ref={list}
          id={id}
          className="type-list"
          popover="manual"
          role="group"
          aria-label={t().history.typeOf(transaction)}
          tabIndex={-1} // where buttons don't take the focus when clicked, it stays in the list
        >
          <p className="caption">{t().history.changeTo(t().transactionTypes[recorded])}</p>
          {(Object.keys(t().transactionTypes) as Type[])
            .filter(type => type !== recorded)
            .map(type => (
              <button key={type} type="button" className="button" onClick={() => choose(type)}>
                {t().transactionTypes[type]}
              </button>
            ))}
        </div>
      )}
    </span>
  );
}

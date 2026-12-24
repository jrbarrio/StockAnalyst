import {type ReactNode, useId, useRef, useState} from 'react';
import {Icon} from './Icon';

const MARGIN = 8;

/** An icon that explains something while the pointer or the focus is on it. */
export function Help({children}: {children: ReactNode}) {
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);

  function place(tooltip: HTMLDivElement | null) {
    if (!tooltip || !button.current) return;
    tooltip.showPopover(); // above everything, so that no scrolling area cuts it
    const icon = button.current.getBoundingClientRect(),
      {width, height} = tooltip.getBoundingClientRect();
    const left = Math.min(Math.max(icon.left + icon.width / 2 - width / 2, MARGIN), window.innerWidth - width - MARGIN);
    const top = icon.top - height - MARGIN;
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${top < MARGIN ? icon.bottom + MARGIN : top}px`;
  }

  return (
    <>
      <button
        ref={button}
        type="button"
        className="help"
        aria-label="Help"
        aria-describedby={open ? id : undefined}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={event => event.key === 'Escape' && setOpen(false)}
      >
        <Icon name="help" />
      </button>
      {open && (
        <div ref={place} id={id} role="tooltip" popover="manual" className="tooltip">
          {children}
        </div>
      )}
    </>
  );
}

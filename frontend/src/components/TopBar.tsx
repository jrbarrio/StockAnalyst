import {type ReactNode, type RefObject, useRef} from 'react';
import {ApiError, stopsThePage, textOf} from '../api/client';
import type {useChooseLanguage} from '../api/queries';
import {currentLanguage} from '../language';
import {t} from '../texts';
import {ignoreSecondClick} from './doubleClick';
import {Icon} from './Icon';
import {LanguageMenu} from './LanguageMenu';
import {Message} from './Message';

interface Props {
  sidebarOpen: boolean;
  onOpenSidebar: () => void;
  copilotOpen: boolean;
  onToggleCopilot: () => void;
  copilotButton: RefObject<HTMLButtonElement | null>;
  choosing: ReturnType<typeof useChooseLanguage>;
}

/** What is at the top of every page, and below it what couldn't be done of what was chosen there. */
export function TopBar({sidebarOpen, onOpenSidebar, copilotOpen, onToggleCopilot, copilotButton, choosing}: Props) {
  const bar = useRef<HTMLElement>(null);
  return (
    <>
      <header ref={bar} className="top-bar" tabIndex={-1}>
        <button
          type="button"
          className="menu-button"
          aria-label={t().layout.openMenu}
          aria-expanded={sidebarOpen}
          onClick={onOpenSidebar}
        >
          <Icon name="menu" />
        </button>
        <LanguageMenu
          value={choosing.isPending ? choosing.variables : currentLanguage()}
          onChange={language => choosing.mutate(language)}
        />
        <button
          ref={copilotButton}
          type="button"
          className="button"
          aria-expanded={copilotOpen}
          onClick={onToggleCopilot}
        >
          <Icon name="copilot" />
          Copilot
        </button>
      </header>
      {choosing.error && !isOnThePage(choosing.error) && (
        <Problem
          onClose={() => {
            choosing.reset();
            bar.current!.focus(); // the button goes, and with it the place of who uses the keyboard
          }}
        >
          {`${t().layout.languageNotChanged} ${textOf(choosing.error)(t())}`}
        </Problem>
      )}
    </>
  );
}

/** An error that stops the page takes its place. */
function isOnThePage(error: Error) {
  return error instanceof ApiError && stopsThePage(error);
}

function Problem({onClose, children}: {onClose: () => void; children: ReactNode}) {
  return (
    <div className="bar-problem">
      <Message kind="error">{children}</Message>
      <button
        type="button"
        className="button plain"
        aria-label={t().common.close}
        onClick={event => {
          ignoreSecondClick(event); // the page moves up
          onClose();
        }}
      >
        <Icon name="close" />
      </button>
    </div>
  );
}

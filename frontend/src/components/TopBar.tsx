import {type RefObject, useRef} from 'react';
import {ApiError, stopsThePage, textOf} from '../api/client';
import type {useChooseLanguage, useExport, useLogOut} from '../api/queries';
import {EXPORT_FORMATS} from '../labels';
import {currentLanguage} from '../language';
import {t} from '../texts';
import {AccountMenu} from './AccountMenu';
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
  pageSlot: (slot: HTMLElement | null) => void; // where the page puts what is only its own
  exporting: ReturnType<typeof useExport>;
  choosing: ReturnType<typeof useChooseLanguage>;
  customerName: string;
  leaving: ReturnType<typeof useLogOut>;
}

/** What is at the top of every page, and below it what couldn't be done of what was chosen there. */
export function TopBar({
  sidebarOpen,
  onOpenSidebar,
  copilotOpen,
  onToggleCopilot,
  copilotButton,
  pageSlot,
  exporting,
  choosing,
  customerName,
  leaving,
}: Props) {
  const bar = useRef<HTMLElement>(null);
  const focusBar = () => bar.current!.focus();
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
        <div ref={pageSlot} className="page-slot" />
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
        <AccountMenu
          name={customerName}
          leaving={leaving.isPending || leaving.isSuccess}
          onLogOut={() => leaving.mutate()}
        />
      </header>
      {exporting.isError && (
        <Problem
          attempt={exporting}
          what={t().exporting.notDownloaded(EXPORT_FORMATS[exporting.variables])}
          onClose={focusBar}
        />
      )}
      {choosing.isError && <Problem attempt={choosing} what={t().layout.languageNotChanged} onClose={focusBar} />}
      {leaving.isError && <Problem attempt={leaving} what={t().layout.stillSignedIn} onClose={focusBar} />}
    </>
  );
}

interface ProblemProps {
  attempt: {error: Error; reset: () => void};
  what: string; // couldn't be done
  onClose: () => void; // the button goes, and with it the place of who uses the keyboard
}

function Problem({attempt: {error, reset}, what, onClose}: ProblemProps) {
  if (error instanceof ApiError && stopsThePage(error)) return null; // it takes the place of the page
  return (
    <div className="bar-problem">
      <Message kind="error">{`${what} ${textOf(error)(t())}`}</Message>
      <button
        type="button"
        className="button plain"
        aria-label={t().common.close}
        onClick={event => {
          ignoreSecondClick(event); // the page moves up
          reset();
          onClose();
        }}
      >
        <Icon name="close" />
      </button>
    </div>
  );
}

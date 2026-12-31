import {createContext, type ReactNode, useContext, useEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {NavLink, useLocation} from 'react-router';
import type {Schemas} from '../api/client';
import {useChooseLanguage, useExport, useLogOut} from '../api/queries';
import {CopilotPanel} from '../copilot/CopilotPanel';
import {Icon, type IconName} from './Icon';
import {TopBar} from './TopBar';
import {t} from '../texts';

const SidebarSlot = createContext<HTMLElement | null>(null);

/** What a page adds to the sidebar, below the navigation. */
export function InSidebar({children}: {children: ReactNode}) {
  const slot = useContext(SidebarSlot);
  return slot && createPortal(children, slot);
}

const TopBarSlot = createContext<HTMLElement | null>(null);

/** What a page adds to the bar at the top. */
export function InTopBar({children}: {children: ReactNode}) {
  const slot = useContext(TopBarSlot);
  return slot && createPortal(children, slot);
}

const Exporting = createContext<ReturnType<typeof useExport> | null>(null);

/** The export that is under way, or the last one, whatever the page was. */
export const useExporting = () => useContext(Exporting)!;

interface Props {
  customer: Schemas['Account'];
  copilotConfigured: boolean;
  children: ReactNode;
}

export function Layout({customer, copilotConfigured, children}: Props) {
  const [sidebarSlot, setSidebarSlot] = useState<HTMLElement | null>(null);
  const [topBarSlot, setTopBarSlot] = useState<HTMLElement | null>(null);
  const [menuOpen, setMenuOpen] = useState(false); // only matters on a phone, where the menu covers the page
  const [copilotOpen, setCopilotOpen] = useState(false);
  const copilotButton = useRef<HTMLButtonElement>(null);
  // Here, so that they stay when the page changes.
  const exporting = useExport();
  const choosing = useChooseLanguage();
  const leaving = useLogOut();
  const location = useLocation();
  const [shownLocation, setShownLocation] = useState(location);
  if (location !== shownLocation) {
    setShownLocation(location);
    setMenuOpen(false);
  }
  const main = useRef<HTMLElement>(null);
  useEffect(() => {
    main.current?.scrollTo(0, 0);
  }, [location.pathname]);

  function closeCopilot() {
    setCopilotOpen(false);
    copilotButton.current?.focus();
  }

  return (
    <SidebarSlot value={sidebarSlot}>
      <div className={`app${menuOpen ? ' menu-open' : ''}${copilotOpen ? ' copilot-open' : ''}`}>
        <aside>
          <button
            type="button"
            className="close-button"
            aria-label={t().layout.closeMenu}
            onClick={() => setMenuOpen(false)}
          >
            <Icon name="close" />
          </button>
          <Navigation />
          <div ref={setSidebarSlot} />
        </aside>
        <div className="content">
          <TopBar
            sidebarOpen={menuOpen}
            onOpenSidebar={() => setMenuOpen(true)}
            copilotOpen={copilotOpen}
            onToggleCopilot={() => setCopilotOpen(!copilotOpen)}
            copilotButton={copilotButton}
            pageSlot={setTopBarSlot}
            exporting={exporting}
            choosing={choosing}
            customerName={customer.display_name}
            leaving={leaving}
          />
          <main ref={main}>
            <TopBarSlot value={topBarSlot}>
              <Exporting value={exporting}>{children}</Exporting>
            </TopBarSlot>
          </main>
        </div>
        <CopilotPanel open={copilotOpen} configured={copilotConfigured} onClose={closeCopilot} />
      </div>
    </SidebarSlot>
  );
}

function Navigation() {
  const location = useLocation();
  const [lastTicker, setLastTicker] = useState(''); // so that coming back to My tickers shows the same one
  if (location.pathname === '/stock' && location.search !== lastTicker) setLastTicker(location.search);
  const names = t().pages;
  const pages: [string, string, IconName][] = [
    ['/', names.portfolio, 'portfolio'],
    [`/stock${lastTicker}`, names.tickers, 'tickers'],
    ['/alerts', names.alerts, 'alerts'],
  ];
  return (
    <nav className="navigation" aria-label={t().layout.navigation}>
      {pages.map(([address, name, icon]) => (
        <NavLink key={icon} to={address} end>
          <Icon name={icon} />
          {name}
        </NavLink>
      ))}
    </nav>
  );
}

import {useMutation} from '@tanstack/react-query';
import {createContext, type ReactNode, useContext, useEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {NavLink, useLocation} from 'react-router';
import {type ApiError, logOut, type Schemas} from '../api/client';
import {setOutage} from '../api/outage';
import {CopilotPanel} from '../copilot/CopilotPanel';
import {Icon, type IconName} from './Icon';
import {t} from '../texts';

const SidebarSlot = createContext<HTMLElement | null>(null);

/** What a page adds to the sidebar, below the navigation. */
export function InSidebar({children}: {children: ReactNode}) {
  const slot = useContext(SidebarSlot);
  return slot && createPortal(children, slot);
}

interface Props {
  customer: Schemas['Account'];
  copilotConfigured: boolean;
  children: ReactNode;
}

export function Layout({customer, copilotConfigured, children}: Props) {
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const [menuOpen, setMenuOpen] = useState(false); // only matters on a phone, where the menu covers the page
  const [copilotOpen, setCopilotOpen] = useState(false);
  const copilotButton = useRef<HTMLButtonElement>(null);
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
    <SidebarSlot value={slot}>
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
          <hr />
          <div className="stack">
            <p className="caption">{t().layout.signedInAs(customer.display_name)}</p>
            <div>
              <LogOutButton />
            </div>
          </div>
          <div ref={setSlot} />
        </aside>
        <div className="content">
          <header className="top-bar">
            <button
              type="button"
              className="menu-button"
              aria-label={t().layout.openMenu}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(true)}
            >
              <Icon name="menu" />
            </button>
            <button
              ref={copilotButton}
              type="button"
              className="button copilot-button"
              aria-expanded={copilotOpen}
              onClick={() => setCopilotOpen(!copilotOpen)}
            >
              <Icon name="copilot" />
              Copilot
            </button>
          </header>
          <main ref={main}>{children}</main>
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
    ['/profile', names.profile, 'profile'],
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

function LogOutButton() {
  const leave = useMutation({
    mutationFn: logOut,
    onSuccess: () => window.location.assign('/'), // a new page, so that nothing of this customer stays in memory
    onError: (error: ApiError) => setOutage(error),
  });
  return (
    <button type="button" className="button" disabled={leave.isPending} onClick={() => leave.mutate()}>
      {t().layout.logOut}
    </button>
  );
}

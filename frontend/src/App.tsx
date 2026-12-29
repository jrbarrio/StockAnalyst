import {useIsFetching, useIsMutating, useQuery} from '@tanstack/react-query';
import {useEffect} from 'react';
import {Navigate, Route, Routes, useLocation} from 'react-router';
import {ApiError, type Schemas, textOf} from './api/client';
import {setOutage, useOutage} from './api/outage';
import {queryClient, sessionQuery} from './api/queries';
import {ErrorBoundary} from './components/ErrorBoundary';
import {Layout} from './components/Layout';
import {Message} from './components/Message';
import {Alerts} from './pages/Alerts';
import {importing} from './pages/portfolio/importing';
import {Portfolio} from './pages/portfolio/Portfolio';
import {Profile} from './pages/Profile';
import {SignIn} from './pages/SignIn';
import {Tickers} from './pages/Tickers';
import {useLanguage} from './language';
import {t} from './texts';

export function App() {
  useLanguage(); // everything is drawn again when it changes
  const busy = useIsFetching() + useIsMutating() > 0;
  return (
    <div id="page" aria-busy={busy}>
      <Page />
    </div>
  );
}

function Page() {
  const location = useLocation();
  const outage = useOutage();
  const {data: session, error} = useQuery(sessionQuery);
  const problem = outage ?? error;
  const customerId = session?.customer?.id;
  useEffect(() => () => importing.close(), [customerId]); // the file is of the customer who chose it
  if (session?.customer) {
    return (
      <Layout customer={session.customer} copilotConfigured={session.copilot_configured}>
        <ErrorBoundary key={location.pathname}>
          {problem ? <Outage error={problem} /> : <Pages customer={session.customer} />}
        </ErrorBoundary>
      </Layout>
    );
  }
  if (problem)
    return (
      <div className="app alone">
        <main>
          <Outage error={problem} />
        </main>
      </div>
    );
  return session ? <SignIn configured={session.sign_in_configured} /> : null;
}

function Pages({customer}: {customer: Schemas['Account']}) {
  return (
    <Routes>
      <Route path="/" element={<Portfolio />} />
      <Route path="/stock" element={<Tickers />} />
      <Route path="/alerts" element={<Alerts />} />
      <Route path="/profile" element={<Profile customer={customer} />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function Outage({error}: {error: Error}) {
  const customerChanged = error instanceof ApiError && error.code === 'customer_changed';
  function retry() {
    if (customerChanged) return window.location.reload(); // so that nothing of the previous customer stays in memory
    setOutage(null);
    // The session stays meanwhile: without it the layout would go, and with it the conversation with the Copilot.
    void queryClient.resetQueries({predicate: ({queryKey}) => queryKey[0] !== sessionQuery.queryKey[0]});
    void queryClient.invalidateQueries({queryKey: sessionQuery.queryKey});
  }
  return (
    <div className="stack">
      <Message kind="error">{textOf(error)(t())}</Message>
      <div>
        <button type="button" className="button" onClick={retry}>
          {customerChanged ? t().common.reload : t().common.tryAgain}
        </button>
      </div>
    </div>
  );
}

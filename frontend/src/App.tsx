import {useIsFetching, useIsMutating, useQuery} from '@tanstack/react-query';
import type {ReactNode} from 'react';
import {Navigate, Route, Routes, useLocation} from 'react-router';
import type {Schemas} from './api/client';
import {setOutage, useOutage} from './api/outage';
import {queryClient, sessionQuery} from './api/queries';
import {ErrorBoundary} from './components/ErrorBoundary';
import {Layout} from './components/Layout';
import {Message} from './components/Message';
import {Alerts} from './pages/Alerts';
import {Profile} from './pages/Profile';
import {SignIn} from './pages/SignIn';
import {Tickers} from './pages/Tickers';

export function App() {
  const busy = useIsFetching() + useIsMutating() > 0;
  return <div id="page" aria-busy={busy}><Page /></div>;
}

function Page() {
  const location = useLocation();
  const outage = useOutage();
  const {data: session, error} = useQuery(sessionQuery);
  const problem = outage ?? error?.message;
  if (session?.customer) {
    return (
      <Layout customer={session.customer}>
        <ErrorBoundary key={location.pathname}>
          {problem ? <Outage message={problem} /> : <Pages customer={session.customer} />}
        </ErrorBoundary>
      </Layout>
    );
  }
  if (problem) return <div className="app alone"><main><Outage message={problem} /></main></div>;
  return session ? <SignIn configured={session.sign_in_configured} /> : null;
}

function Pages({customer}: {customer: Schemas['Account']}) {
  return (
    <Routes>
      <Route path="/" element={<ToCome title="My portfolio" />} />
      <Route path="/stock" element={<Tickers />} />
      <Route path="/alerts" element={<Alerts />} />
      <Route path="/profile" element={<Profile customer={customer} />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function ToCome({title}: {title: string}): ReactNode {
  return <div className="stack"><h1>{title}</h1><Message>This page is only in the other version for now.</Message></div>;
}

function Outage({message}: {message: string}) {
  function retry() {
    setOutage(null);
    void queryClient.resetQueries();
  }
  return (
    <div className="stack">
      <Message kind="error">{message}</Message>
      <div><button type="button" className="button" onClick={retry}>Try again</button></div>
    </div>
  );
}

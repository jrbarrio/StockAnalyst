import {QueryClientProvider} from '@tanstack/react-query';
import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter} from 'react-router';
import {queryClient} from './api/queries';
import {App} from './App';
import {browserLanguage, setLanguage, visitorsChoice} from './language';
import './styles.css';

setLanguage(visitorsChoice.read() ?? browserLanguage()); // until it is known who has signed in

// The browser can keep a page as it was, to show it again with Back: also after logging out, to whoever comes next.
window.addEventListener('pageshow', ({persisted}) => persisted && window.location.reload());

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);

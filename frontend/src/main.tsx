import {QueryClientProvider} from '@tanstack/react-query';
import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter} from 'react-router';
import {queryClient} from './api/queries';
import {App} from './App';
import {browserLanguage, setLanguage, visitorsChoice} from './language';
import './styles.css';

setLanguage(visitorsChoice.read() ?? browserLanguage()); // until it is known who has signed in

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);

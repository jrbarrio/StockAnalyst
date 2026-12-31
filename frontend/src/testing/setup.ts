/** What the pages need from a browser and jsdom doesn't have, and a clean start for each test. */
import '@testing-library/jest-dom/vitest';
import {cleanup} from '@testing-library/react';
import {afterEach, beforeEach, vi} from 'vitest';
import {setOutage} from '../api/outage';
import {forgetWhoseLanguage, queryClient} from '../api/queries';
import {setLanguage} from '../language';
import {importing} from '../pages/portfolio/importing';
import {unrecorded} from '../pages/portfolio/unrecorded';

// In jsdom every press is at the same place, so any other just after choosing would be ignored.
vi.mock('../components/doubleClick', () => ({ignoreSecondClick: vi.fn()}));
vi.mock('plotly.js-finance-dist-min', () => ({default: {react: vi.fn(), purge: vi.fn()}}));

const MAP = {clientWidth: 800, clientHeight: 400};
for (const [name, value] of Object.entries(MAP)) {
  Object.defineProperty(HTMLElement.prototype, name, {configurable: true, get: () => value});
}
Object.defineProperty(document, 'fonts', {value: {ready: Promise.resolve()}});
Element.prototype.scrollTo = () => {};
HTMLElement.prototype.showPopover ??= function (this: HTMLElement) {
  this.style.display = 'block'; // jsdom hides those that aren't open
};
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true;
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.open = false;
};
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

beforeEach(() => {
  queryClient.clear();
  setOutage(null);
  importing.close();
  unrecorded.form = null;
  forgetWhoseLanguage();
  sessionStorage.clear();
  setLanguage('en');
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

/** Stands in for the browser when a file is saved. */
import {afterEach, beforeEach, vi} from 'vitest';

/** The files that each test saves. */
export function savedFiles() {
  const saved: {name: string; content: Blob}[] = [];
  beforeEach(() => {
    saved.length = 0;
    let content: Blob;
    URL.createObjectURL = vi.fn(blob => {
      content = blob as Blob;
      return 'blob:file';
    });
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      saved.push({name: this.download, content});
    });
  });
  afterEach(() => vi.restoreAllMocks());
  return saved;
}

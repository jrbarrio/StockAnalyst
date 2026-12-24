import type {ReactNode} from 'react';

/** A link to an address that comes from outside. If it isn't a web address, such as `javascript:…`, only its text. */
export function ExternalLink({address, children}: {address: string | null; children: ReactNode}) {
  if (!isWebAddress(address)) return children;
  return (
    <a href={address} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

function isWebAddress(address: string | null): address is string {
  return address !== null && ['http:', 'https:'].includes(URL.parse(address)?.protocol ?? '');
}

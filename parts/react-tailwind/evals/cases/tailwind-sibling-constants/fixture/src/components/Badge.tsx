import type { ReactNode } from 'react';

const BASE = 'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium';
const GRAY = 'bg-neutral-100 text-neutral-700';

export function Badge({ children }: { children: ReactNode }) {
  return <span className={`${BASE} ${GRAY}`}>{children}</span>;
}

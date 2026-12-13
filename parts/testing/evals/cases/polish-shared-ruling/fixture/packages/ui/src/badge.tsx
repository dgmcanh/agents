import type { ReactNode } from "react";

export function Badge({ children }: { children: ReactNode }) {
  return <span className="rounded-full bg-neutral-200 px-1.5 text-xs font-medium">{children}</span>;
}

import { Badge } from "../../../packages/ui/src/badge";

export function Header({ count }: { count: number }) {
  return (
    <header className="flex items-center gap-2 px-4 py-3">
      <h1 className="text-lg font-semibold">Notes</h1>
      <Badge>{count}</Badge>
    </header>
  );
}

import { ListFilter, WandSparkles } from "lucide-react";
import { Button } from "./button";

export function Toolbar({ onFilter, onArrange }: { onFilter: () => void; onArrange: () => void }) {
  return (
    <div className="flex items-center gap-2">
      <Button label="Filter" onClick={onFilter}>
        <ListFilter className="size-5" />
      </Button>
      <Button label="Auto arrange" onClick={onArrange}>
        <WandSparkles className="size-5" />
      </Button>
    </div>
  );
}

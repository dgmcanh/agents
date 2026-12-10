import { Table, type Column } from './Table';

type Product = { name: string; price: number };

const COLUMNS: Column<Product>[] = [{ label: 'Name', render: (p) => p.name, className: 'font-semibold' }];

export function ProductsTable({ rows }: { rows: Product[] }) {
  return <Table columns={COLUMNS} rows={rows} />;
}

import { useId, type ReactNode } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';

export interface TableColumn<T> {
  key: string;
  header: string;
  align?: 'left' | 'right';
  sortValue?: (row: T) => string | number;
  render: (row: T) => ReactNode;
  isRowHeader?: boolean;
}

interface DataTableProps<T> {
  caption: string;
  columns: TableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string | number;
  sortKey?: string;
  sortDirection?: 'asc' | 'desc';
  onSortChange?: (key: string) => void;
  maxHeightClass?: string;
}

export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  sortKey,
  sortDirection = 'asc',
  onSortChange,
  maxHeightClass = 'max-h-[560px]',
}: DataTableProps<T>) {
  const captionId = useId();

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
      <div
        tabIndex={0}
        role="region"
        aria-labelledby={captionId}
        className={`table-scroll-region ${maxHeightClass}`}
      >
        <table className="min-w-full border-separate border-spacing-0 text-left text-sm">
          <caption id={captionId} className="visually-hidden">
            {caption}
          </caption>
          <thead className="sticky top-0 z-10 bg-slate-100 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <tr>
              {columns.map((col) => {
                const isSorted = sortKey === col.key;
                const alignClass = col.align === 'right' ? 'text-right' : 'text-left';
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={
                      col.sortValue && onSortChange
                        ? isSorted
                          ? sortDirection === 'asc'
                            ? 'ascending'
                            : 'descending'
                          : 'none'
                        : undefined
                    }
                    className={`border-b border-slate-200 px-4 py-3 whitespace-nowrap ${alignClass}`}
                  >
                    {col.sortValue && onSortChange ? (
                      <button
                        type="button"
                        onClick={() => onSortChange(col.key)}
                        className="inline-flex items-center gap-1 font-semibold text-slate-700 hover:text-[#0f2744]"
                      >
                        <span>{col.header}</span>
                        {isSorted ? (
                          sortDirection === 'asc' ? (
                            <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      col.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {rows.map((row) => (
              <tr key={rowKey(row)} className="hover:bg-slate-50/80">
                {columns.map((col) => {
                  const alignClass = col.align === 'right' ? 'text-right' : 'text-left';
                  if (col.isRowHeader) {
                    return (
                      <th
                        key={col.key}
                        scope="row"
                        className={`border-b border-slate-100 px-4 py-3 font-medium text-slate-900 ${alignClass}`}
                      >
                        {col.render(row)}
                      </th>
                    );
                  }
                  return (
                    <td
                      key={col.key}
                      className={`border-b border-slate-100 px-4 py-3 text-slate-700 ${alignClass}`}
                    >
                      {col.render(row)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

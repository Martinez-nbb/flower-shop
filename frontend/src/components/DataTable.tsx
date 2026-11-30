import type { ReactNode } from "react";

import { formatValue } from "../format";
import type { ColumnKind, Row } from "../types";

export interface TableColumn {
  name: string;
  label: string;
  kind?: ColumnKind;
  render?: (row: Row) => ReactNode;
}

interface DataTableProps {
  columns: TableColumn[];
  rows: Row[];
  rowKey: (row: Row) => string | number;
  actions?: (row: Row) => ReactNode;
  emptyText?: string;
}

export default function DataTable({ columns, rows, rowKey, actions, emptyText }: DataTableProps) {
  if (rows.length === 0) {
    return <div className="empty-state">{emptyText ?? "Записей пока нет"}</div>;
  }

  return (
    <div className="table-wrapper">
      <table className="data-table">
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.name}>{column.label}</th>
            ))}
            {actions && <th className="actions-column">Действия</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)}>
              {columns.map((column) => (
                <td key={column.name}>
                  {column.render
                    ? column.render(row)
                    : formatValue(
                        row[`${column.name}__label`] ?? row[column.name],
                        column.kind,
                        column.label,
                      )}
                </td>
              ))}
              {actions && <td className="actions-column">{actions(row)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

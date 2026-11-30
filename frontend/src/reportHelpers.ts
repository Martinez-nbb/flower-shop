import type { ColumnKind } from "./types";

export function inferReportKind(name: string, label: string): ColumnKind {
  if (/^needs_|^is_/.test(name)) {
    return "bool";
  }
  if (/date/.test(name)) {
    return "date";
  }
  if (/count|_id$/.test(name)) {
    return "int";
  }
  if (/revenue|sum|total|avg|spent|discount|price|amount|consumption|stockout/i.test(name)) {
    return "decimal";
  }
  if (/₽|цена|сумма|выручка/i.test(label)) {
    return "decimal";
  }
  return "text";
}

export type Role = "admin" | "user";

export interface User {
  user_id: number;
  email: string;
  full_name: string;
  role: Role;
  employee_id: number | null;
}

export type ColumnKind = "text" | "int" | "decimal" | "date" | "datetime" | "select" | "ref" | "bool";

export interface ColumnMeta {
  name: string;
  label: string;
  kind: ColumnKind;
  required: boolean;
  readonly: boolean;
  min_length: number | null;
  max_length: number | null;
  min_value: string | null;
  max_value: string | null;
  choices: string[];
  ref_table: string | null;
  default: string | number | boolean | null;
  server_default: boolean;
}

export interface TableMeta {
  name: string;
  label: string;
  description: string;
  pk: string[];
  columns: ColumnMeta[];
  can_write: boolean;
  supports_update: boolean;
}

export type Row = Record<string, unknown>;

export interface Option {
  id: number;
  label: string;
}

export interface ViewActionMeta {
  kind: "insert" | "update" | "delete";
  label: string;
  pk: string | null;
  fields: ColumnMeta[];
}

export interface ViewMeta {
  name: string;
  label: string;
  description: string;
  columns: { name: string; label: string }[];
  actions: ViewActionMeta[];
}

export interface ReportParam {
  name: string;
  label: string;
  kind: "date" | "int" | "decimal" | "ref";
  required: boolean;
  default?: string | number | null;
  min?: number;
  max?: number;
  ref_table?: string;
}

export interface ReportColumn {
  name: string;
  label: string;
}

export interface ReportMeta {
  name: string;
  label: string;
  description: string;
  params: ReportParam[];
  items?: boolean;
  columns: ReportColumn[];
}

export interface SearchScope {
  name: string;
  label: string;
  description: string;
  placeholder: string;
  columns: ReportColumn[];
}

export interface Summary {
  products_count: number;
  clients_count: number;
  employees_count: number;
  cheques_today: number;
  revenue_today: string;
  low_stock_count: number;
  active_deliveries: number;
}

export interface SecurityExample {
  title: string;
  payload: string;
  effect: string;
}

export interface SecurityInfo {
  title: string;
  summary: string;
  examples: SecurityExample[];
  defense: string[];
  columns: ReportColumn[];
}

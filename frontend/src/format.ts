import type { ColumnKind } from "./types";

const money = new Intl.NumberFormat("ru-RU", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const number = new Intl.NumberFormat("ru-RU", {
  maximumFractionDigits: 3,
});

function pad(value: number): string {
  return value.toString().padStart(2, "0");
}

export function formatDate(value: unknown): string {
  if (typeof value !== "string" || !value) {
    return "—";
  }
  const [year, month, day] = value.slice(0, 10).split("-");
  if (!year || !month || !day) {
    return value;
  }
  return `${day}.${month}.${year}`;
}

export function formatDateTime(value: unknown): string {
  if (typeof value !== "string" || !value) {
    return "—";
  }
  const datePart = formatDate(value);
  const timePart = value.length >= 16 ? value.slice(11, 16) : "";
  return timePart ? `${datePart}, ${timePart}` : datePart;
}

export function formatValue(value: unknown, kind?: ColumnKind, label?: string): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  if (kind === "bool") {
    return value ? "Да" : "Нет";
  }
  if (kind === "date") {
    return formatDate(value);
  }
  if (kind === "datetime") {
    return formatDateTime(value);
  }
  if (kind === "int") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? number.format(parsed) : String(value);
  }
  if (kind === "decimal") {
    const parsed = Number(value);
    if (!Number.isFinite(parsed)) {
      return String(value);
    }
    const isMoney = label ? /₽|цена|сумма|стоимость|выручка|скидка/i.test(label) : false;
    return isMoney ? money.format(parsed) : number.format(parsed);
  }
  return String(value);
}

export function toInputValue(value: unknown, kind: ColumnKind): string {
  if (value === null || value === undefined) {
    return "";
  }
  if (kind === "datetime") {
    return String(value).slice(0, 16);
  }
  if (kind === "date") {
    return String(value).slice(0, 10);
  }
  return String(value);
}

export function todayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function formatRole(role: string): string {
  return role === "admin" ? "Администратор" : "Пользователь";
}

import type { Option } from "./types";

const BASE = "";

let csrfToken = "";
const optionsCache = new Map<string, Option[]>();

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function setCsrfToken(token: string): void {
  csrfToken = token;
}

export function getCsrfToken(): string {
  if (csrfToken) {
    return csrfToken;
  }
  const match = document.cookie.match(/(?:^|;\s*)fs_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = {};

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (method !== "GET") {
    headers["X-CSRF-Token"] = getCsrfToken();
  }

  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      headers,
      credentials: "include",
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError("Нет связи с сервером. Проверьте, запущен ли бэкенд.", 0);
  }

  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : "Не удалось выполнить запрос";
    if (response.status === 401 && path !== "/api/auth/me") {
      window.dispatchEvent(new Event("shop:unauthorized"));
    }
    throw new ApiError(detail, response.status);
  }

  return data as T;
}

export async function loadOptions(table: string, force = false): Promise<Option[]> {
  if (!force && optionsCache.has(table)) {
    return optionsCache.get(table) as Option[];
  }
  const options = await api<Option[]>(`/api/tables/${table}/options`);
  optionsCache.set(table, options);
  return options;
}

export function clearOptionsCache(): void {
  optionsCache.clear();
}

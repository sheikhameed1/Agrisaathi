export class ApiError extends Error {
  status: number;
  code: string;
  requestId?: string;

  constructor(status: number, code: string, message: string, requestId?: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

let inMemoryCsrf: string | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrf = token;
}

function getCookieValue(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrf || getCookieValue("agrisaathi_csrf");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  const resp = await fetch(`/api/v1${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  if (!resp.ok) {
    let payload: { code?: string; message?: string; request_id?: string } = {};
    try {
      payload = await resp.json();
    } catch {
      payload = {};
    }
    throw new ApiError(
      resp.status,
      payload.code || `HTTP_${resp.status}`,
      payload.message || "Request failed. Please try again.",
      payload.request_id
    );
  }

  return (await resp.json()) as T;
}

type UnauthorizedHandler = () => void;

let onUnauthorizedCallback: UnauthorizedHandler | null = null;
let onRequestStartCallback: (() => void) | null = null;
let onRequestEndCallback: (() => void) | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler): void {
  onUnauthorizedCallback = handler;
}

export function setRequestActivityHandlers(
  onStart: () => void,
  onEnd: () => void,
): void {
  onRequestStartCallback = onStart;
  onRequestEndCallback = onEnd;
}

export class ApiError extends Error {
  status: number;
  details?: string[];

  constructor(message: string, status: number, details?: string[]) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  body?: unknown;
  headers?: Record<string, string>;
  skipUnauthorizedHandler?: boolean;
}

function buildQueryString(params?: Record<string, string | number | undefined | null>): string {
  if (!params) return '';
  const search = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      search.set(k, String(v));
    }
  }
  const q = search.toString();
  return q ? `?${q}` : '';
}

export class ApiClient {
  static async request<T>(url: string, options: RequestOptions = {}): Promise<T> {
    const headers: Record<string, string> = {
      'X-Requested-With': 'XMLHttpRequest',
      ...(options.headers ?? {}),
    };

    let body: BodyInit | undefined;
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(options.body);
    }

    onRequestStartCallback?.();
    try {
      const res = await fetch(url, {
        method: options.method ?? 'GET',
        credentials: 'same-origin',
        headers,
        body,
      });

      if (res.status === 401 && !options.skipUnauthorizedHandler) {
        onUnauthorizedCallback?.();
      }

      if (!res.ok) {
        const payload = (await res.json().catch(() => ({}))) as {
          message?: string;
          detail?: string;
          details?: string[];
        };
        const message =
          payload.message || payload.detail || `Ошибка сервера (${res.status})`;
        throw new ApiError(message, res.status, payload.details);
      }

      if (res.status === 204) {
        return undefined as T;
      }

      const contentType = res.headers.get('content-type') ?? '';
      if (contentType.includes('application/json')) {
        return (await res.json()) as T;
      }
      return undefined as T;
    } finally {
      onRequestEndCallback?.();
    }
  }

  static get<T>(
    url: string,
    params?: Record<string, string | number | undefined | null>,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ): Promise<T> {
    return this.request<T>(`${url}${buildQueryString(params)}`, {
      ...options,
      method: 'GET',
    });
  }

  static post<T>(
    url: string,
    body?: unknown,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ): Promise<T> {
    return this.request<T>(url, { ...options, method: 'POST', body });
  }

  static put<T>(
    url: string,
    body?: unknown,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ): Promise<T> {
    return this.request<T>(url, { ...options, method: 'PUT', body });
  }

  static delete<T = void>(
    url: string,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ): Promise<T> {
    return this.request<T>(url, { ...options, method: 'DELETE' });
  }

  static async downloadBlob(
    url: string,
    fallbackFilename: string,
    params?: Record<string, string | number | undefined | null>,
  ): Promise<void> {
    onRequestStartCallback?.();
    try {
      const res = await fetch(`${url}${buildQueryString(params)}`, {
        credentials: 'same-origin',
        headers: {
          'X-Requested-With': 'XMLHttpRequest',
        },
      });
      if (res.status === 401) {
        onUnauthorizedCallback?.();
        throw new ApiError('Сессия истекла', 401);
      }
      if (!res.ok) {
        const payload = (await res.json().catch(() => ({}))) as {
          message?: string;
          detail?: string;
        };
        throw new ApiError(
          payload.message || payload.detail || 'Не удалось скачать файл',
          res.status,
        );
      }

      const blob = await res.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = fallbackFilename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(objectUrl);
    } finally {
      onRequestEndCallback?.();
    }
  }
}

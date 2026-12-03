import { clearToken, getToken } from "@/lib/auth/tokenStore";
import type { ApiErrorBody } from "./types";

// Empty in development (the Next.js rewrite forwards /api). In production set NEXT_PUBLIC_API_BASE_URL.
const BASE_URL: string = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

/** Any failed request. `status` 0 means the server could not be reached at all. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly requestId: string | null = null,
    public readonly details: unknown = undefined,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Query;
  signal?: AbortSignal;
  /** false for login and registration: they carry no token and a 401 there is not "session expired". */
  auth?: boolean;
  /** "blob" for file downloads. The default is JSON. */
  responseType?: "json" | "blob";
}

let onUnauthorized: (() => void) | null = null;

/** The auth layer registers what happens when the server says the token is no longer valid. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

function buildUrl(path: string, query?: Query): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) params.set(key, String(value));
  }
  const qs = params.toString();
  return `${BASE_URL}${path}${qs ? `?${qs}` : ""}`;
}

async function readError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as Partial<ApiErrorBody>;
    if (body.error && typeof body.error.message === "string") {
      return new ApiError(
        response.status,
        body.error.code ?? "http_error",
        body.error.message,
        body.error.request_id ?? null,
        body.error.details,
      );
    }
  } catch {
    /* not JSON (for example a proxy error page): fall through to the generic message */
  }
  return new ApiError(response.status, "http_error", `The server returned an error (${response.status}).`);
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, query, signal, auth = true, responseType = "json" } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = auth ? getToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;
  // A FormData body (file upload) must NOT get a Content-Type from us: the browser adds it together
  // with the multipart boundary. Setting it by hand breaks the upload.
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error; // caller cancelled
    throw new ApiError(0, "network_error", "Cannot reach the server. Check that the backend is running.");
  }

  if (!response.ok) {
    if (response.status === 401 && token) {
      clearToken(); // expired or revoked: the stored token is useless
      onUnauthorized?.();
    }
    throw await readError(response);
  }
  if (response.status === 204) return undefined as T;
  if (responseType === "blob") return (await response.blob()) as T;
  return (await response.json()) as T;
}

/** A message safe to show a person: the server's text plus any per-field details it sent. */
export function describeError(error: unknown): string {
  if (!(error instanceof ApiError)) return "Something went wrong. Please try again.";
  const details = Array.isArray(error.details) ? error.details : [];
  const lines = details
    .map((d) => (d && typeof d === "object" && "message" in d ? String((d as { message: unknown }).message) : ""))
    .filter(Boolean);
  return lines.length > 0 ? `${error.message} ${lines.join(" ")}` : error.message;
}

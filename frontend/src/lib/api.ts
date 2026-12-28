// One small client for the Django backend. Every call goes to /api/... on this same address (see next.config.mjs).
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

type Method = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";

export async function api<T = unknown>(method: Method, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-DSP-Client": "web" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data: Record<string, unknown> = {};
  try {
    data = await res.json();
  } catch {
    /* an empty or non-JSON answer */
  }
  if (!res.ok) {
    const message = (data.message as string) || (data.error as string) || "Something went wrong.";
    throw new ApiError(res.status, (data.code as string) || "ERROR", message);
  }
  return data as T;
}

export const get = <T,>(path: string) => api<T>("GET", path);
export const post = <T,>(path: string, body?: unknown) => api<T>("POST", path, body ?? {});
export const patch = <T,>(path: string, body: unknown) => api<T>("PATCH", path, body);
export const del = <T,>(path: string) => api<T>("DELETE", path);

/** Send a file (multipart). The browser sets the content type itself, so it is not set here. */
export async function upload<T = unknown>(path: string, file: File, field = "file"): Promise<T> {
  const form = new FormData();
  form.append(field, file);
  const res = await fetch(`/api${path}`, { method: "POST", credentials: "same-origin", headers: { "X-DSP-Client": "web" }, body: form });
  let data: Record<string, unknown> = {};
  try { data = await res.json(); } catch { /* an empty answer */ }
  if (!res.ok) throw new ApiError(res.status, (data.code as string) || "ERROR", (data.message as string) || "Could not upload the file.");
  return data as T;
}

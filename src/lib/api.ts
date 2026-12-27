// Calls the API in api/. Only the web server does this: the browser never sees the API or the token.
import "server-only";
import { cookies } from "next/headers";
import type { components } from "./api-types";

export type Schemas = components["schemas"];

export const SESSION = "session";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const token = (await cookies()).get(SESSION)?.value;
  const response = await fetch(`${process.env.API_URL ?? "http://127.0.0.1:8000"}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
      ...(body !== undefined && { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    const detail: unknown = problem?.detail; // A list when the request itself was malformed.
    throw new ApiError(response.status, typeof detail === "string" ? detail : response.statusText);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

// Undefined for a guest, and for someone whose sign-in has expired.
export async function findLearner(): Promise<Schemas["Me"] | undefined> {
  if (!(await cookies()).has(SESSION)) return undefined;
  try {
    return await api<Schemas["Me"]>("/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return undefined;
    throw error;
  }
}

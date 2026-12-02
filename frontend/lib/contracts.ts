export type Algorithm = "fixed-window" | "sliding-window" | "token-bucket";
export const names: Record<Algorithm, string> = {
  "fixed-window": "Fixed Window",
  "sliding-window": "Sliding Window",
  "token-bucket": "Token Bucket",
};
export interface Config {
  algorithm: Algorithm;
  clients: number;
  requests_per_client: number;
  concurrency: number;
  interval_ms: number;
  shared_key: boolean;
  limit?: number;
  window_seconds?: number;
  capacity?: number;
  refill_rate?: number | string;
}
export interface Scenario {
  id: string;
  name: string;
  description: string;
  config: Config;
}
export interface Entry {
  request_id: string;
  client_id: string;
  method: string;
  endpoint: string;
  timestamp_ms: number;
  status: number | null;
  headers: Record<string, string>;
  body: string | null;
  latency_ms: number;
  error?: string;
}
export interface Run {
  run_id: string;
  scenario_id: string | null;
  status: "queued" | "running" | "completed" | "cancelled" | "failed";
  config: Config;
  reason: string | null;
  planned: number;
  attempted: number;
  recorded: number;
  metrics: {
    allowed: number;
    rejected: number;
    errors: number;
    success_rate: number;
    rejection_rate: number;
    average_latency_ms: number | null;
    min_latency_ms: number | null;
    max_latency_ms: number | null;
    requests_per_second: number | null;
  };
}
export interface Page {
  records: Entry[];
  next_cursor: number;
}
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const res = await fetch("/api/" + path, { cache: "no-store", ...options });
  if (!res.ok) {
    const detail = (await res.json().catch(() => ({}))).detail;
    const message =
      res.status === 429
        ? `Run capacity is busy. Try again in ${res.headers.get("Retry-After") ?? "a few"} seconds.`
        : typeof detail === "string"
          ? detail
          : Array.isArray(detail)
            ? detail.map((d) => d.msg).join(". ")
            : `API returned HTTP ${res.status}.`;
    throw new ApiError(res.status, message);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

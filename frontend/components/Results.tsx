import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ChevronRight,
  ListFilter,
  RadioTower,
  X,
} from "lucide-react";
import { Config, Entry, names, Run } from "../lib/contracts";

const fmt = (n: number | null | undefined, digits = 1) =>
  n == null
    ? "—"
    : n.toLocaleString(undefined, { maximumFractionDigits: digits });
function category(r: Entry) {
  if (r.status === 429) return "rejected";
  return r.status !== null && r.status >= 200 && r.status < 300
    ? "allowed"
    : "errors";
}
function Timeline({ rows }: { rows: Entry[] }) {
  const times = rows.map((r) => r.timestamp_ms);
  const start = Math.min(...times);
  const span = rows.length ? Math.max(1, Math.max(...times) - start + 1) : 1;
  const bins = Array.from({ length: 24 }, () => ({
    allowed: 0,
    rejected: 0,
    errors: 0,
  }));
  for (const row of rows)
    bins[Math.floor(((row.timestamp_ms - start) * 24) / span)][category(row)]++;
  const peak = Math.max(
    1,
    ...bins.map((b) => b.allowed + b.rejected + b.errors),
  );
  return (
    <div className="timeline">
      <div
        className="plot"
        role="img"
        aria-label={
          rows.length
            ? `Request counts across ${fmt(span / 1000, 3)} seconds, peak ${peak} per interval`
            : "No recorded requests yet"
        }
      >
        {bins.map((b, i) => (
          <div
            className="bin"
            key={i}
            title={`${b.allowed} allowed, ${b.rejected} rejected, ${b.errors} errors`}
          >
            {(["allowed", "rejected", "errors"] as const).map((k) => (
              <i
                key={k}
                className={k}
                style={{ height: (100 * b[k]) / peak + "%" }}
              />
            ))}
          </div>
        ))}
        {!rows.length && (
          <div className="emptyplot">
            <RadioTower />
            <strong>Waiting for traffic</strong>
            <span>Run a test to see requests over time.</span>
          </div>
        )}
      </div>
      <div className="axis">
        <span>0 s</span>
        <span>Elapsed time</span>
        <span>{rows.length ? fmt(span / 1000, 3) + " s" : "—"}</span>
      </div>
    </div>
  );
}
function Inspector({ row, close }: { row: Entry; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  let body = row.body ?? row.error ?? "No response body";
  try {
    body = JSON.stringify(JSON.parse(body), null, 2);
  } catch {}
  return (
    <dialog ref={ref} onCancel={close} aria-labelledby="inspect-title">
      <div className="panelhead">
        <h2 id="inspect-title">Request inspector</h2>
        <button aria-label="Close inspector" onClick={close}>
          <X />
        </button>
      </div>
      <code>
        {row.method} {row.endpoint}
      </code>
      <p className="mono">
        {row.client_id} / {row.status ?? "Transport error"} /{" "}
        {fmt(row.latency_ms, 3)} ms
      </p>
      {row.status === 429 && row.headers["retry-after"] && (
        <p className="retry-info">Retry after {row.headers["retry-after"]} {row.headers["retry-after"] === "1" ? "second" : "seconds"}.</p>
      )}
      <h3>Response headers</h3>
      <pre>
        {Object.entries(row.headers)
          .map(([k, v]) => k + ": " + v)
          .join("\n") || "No response headers"}
      </pre>
      <h3>Response body</h3>
      <pre>{body}</pre>
    </dialog>
  );
}
export function ActivityFeed({ rows }: { rows: Entry[] }) {
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<Entry | null>(null);
  const filtered = rows
    .filter((r) => filter === "all" || category(r) === filter)
    .slice()
    .reverse();
  return (
    <section className="panel feed">
      <div className="panelhead">
        <h2>
          <Activity />
          Request activity
        </h2>
        <label className="filter">
          <ListFilter />
          <select
            aria-label="Filter requests"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="all">All responses</option>
            <option value="allowed">Allowed</option>
            <option value="rejected">Rejected</option>
            <option value="errors">Errors</option>
          </select>
        </label>
      </div>
      <div className="tablewrap">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Client</th>
              <th>Response</th>
              <th>Latency</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={r.request_id}>
                <td>{new Date(r.timestamp_ms).toLocaleTimeString()}</td>
                <td>{r.client_id}</td>
                <td className={category(r)}>
                  {r.status ?? "Error"} {category(r)}
                </td>
                <td>{fmt(r.latency_ms, 3)} ms</td>
                <td>
                  <button
                    aria-label={`Inspect ${r.status ?? "error"} request ${r.request_id}`}
                    onClick={() => setSelected(r)}
                  >
                    Inspect <ChevronRight size={14} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!filtered.length && (
        <p className="emptyfeed">
          {rows.length
            ? "No responses match this filter."
            : "Individual responses will appear here."}
        </p>
      )}
      {selected && <Inspector row={selected} close={() => setSelected(null)} />}
    </section>
  );
}
export function Results({
  run,
  rows,
  status,
  config,
  clear,
}: {
  run: Run | null;
  rows: Entry[];
  status: string;
  config: Config;
  clear: () => void;
}) {
  const m = run?.metrics;
  const values = [
    ["Requests", run?.recorded],
    ["Allowed", m?.allowed],
    ["Rejected", m?.rejected],
    ["Errors", m?.errors],
  ] as const;
  return (
    <section className="panel results">
      <div className="panelhead">
        <h2>
          <Activity />
          Run overview
        </h2>
        <span role="status" className="state">
          {status}
        </span>
      </div>
      <div className="metrics">
        {values.map(([name, value]) => (
          <div key={name}>
            <span>{name}</span>
            <strong className={name.toLowerCase()}>{fmt(value, 0)}</strong>
          </div>
        ))}
      </div>
      <div className="charthead">
        <h3>Traffic timeline</h3>
        <div className="legend">
          <span className="allowed">Allowed</span>
          <span className="rejected">Rejected</span>
          {!!m?.errors && <span className="errors">Errors</span>}
        </div>
      </div>
      <Timeline rows={rows} />
      <div className="distribution">
        <h3>Response distribution</h3>
        <div className="track">
          {m && run?.attempted ? (
            <>
              <i
                className="allowed"
                style={{ width: m.success_rate * 100 + "%" }}
              />
              <i
                className="rejected"
                style={{ width: m.rejection_rate * 100 + "%" }}
              />
              <i
                className="errors"
                style={{ width: (m.errors / run.attempted) * 100 + "%" }}
              />
            </>
          ) : null}
        </div>
        <span>{fmt(m ? m.success_rate * 100 : null)}% allowed</span>
        <span>{fmt(m ? m.rejection_rate * 100 : null)}% rejected</span>
      </div>
      <div className="stats">
        {[
          ["Avg latency", m?.average_latency_ms, "ms"],
          ["Min", m?.min_latency_ms, "ms"],
          ["Max", m?.max_latency_ms, "ms"],
          ["Throughput", m?.requests_per_second, "req/s"],
        ].map(([label, value, unit]) => (
          <div key={label}>
            <span>{label}</span>
            <b>
              {fmt(value as number | undefined)} <small>{unit}</small>
            </b>
          </div>
        ))}
      </div>
      {run && (
        <div className="rundetail">
          <details>
            <summary>Run configuration · {names[run.config.algorithm]}</summary>
            <pre>{JSON.stringify(run.config, null, 2)}</pre>
          </details>
          <span>
            {run.recorded} / {run.planned} recorded · {run.attempted} attempted
          </span>
          {run.reason && <p>{run.reason}</p>}
          {["completed", "failed", "cancelled"].includes(run.status) && (
            <button onClick={clear}>Clear results</button>
          )}
        </div>
      )}
      {!run && (
        <div className="footnote">
          {names[config.algorithm]} <span>/</span>{" "}
          {config.shared_key ? "Shared allowance" : "Per-client allowance"}
        </div>
      )}
    </section>
  );
}

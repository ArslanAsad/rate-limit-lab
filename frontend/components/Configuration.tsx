import { SlidersHorizontal, Play, Square } from "lucide-react";
import { Algorithm, Config, names } from "../lib/contracts";

type Props = {
  config: Config;
  change: (c: Config) => void;
  launch: () => void;
  cancel: () => void;
  active: boolean;
  busy: boolean;
  ran: boolean;
};
export default function Configuration({
  config: c,
  change,
  launch,
  cancel,
  active,
  busy,
  ran,
}: Props) {
  const total = c.clients * c.requests_per_client;
  const problem =
    total > 500
      ? "A run can generate up to 500 requests."
      : (total - 1) * c.interval_ms > 85000
        ? "Dispatch all requests within 85 seconds. Reduce the interval or request count."
        : "";
  function algorithm(a: Algorithm) {
    const { capacity, refill_rate, limit, window_seconds, ...traffic } = c;
    change(
      a === "token-bucket"
        ? {
            ...traffic,
            algorithm: a,
            capacity: capacity ?? 10,
            refill_rate: refill_rate ?? 1,
          }
        : {
            ...traffic,
            algorithm: a,
            limit: limit ?? 10,
            window_seconds: window_seconds ?? 60,
          },
    );
  }
  function field(
    key: keyof Config,
    label: string,
    min: number,
    max: number,
    step = 1,
  ) {
    const value = c[key];
    return (
      <label key={key}>
        {label}
        <input
          type="number"
          required
          min={min}
          max={max}
          step={step}
          value={Number.isNaN(value) ? "" : String(value ?? "")}
          onChange={(e) => change({ ...c, [key]: e.target.valueAsNumber })}
        />
      </label>
    );
  }
  return (
    <section className="panel controls">
      <div className="panelhead">
        <h2>
          <SlidersHorizontal />
          Configuration
        </h2>
        {active ? (
          <button
            className="primary"
            type="button"
            disabled={busy}
            onClick={cancel}
          >
            <Square />
            Cancel run
          </button>
        ) : (
          <button
            className="primary"
            form="configure-run"
            disabled={busy || !!problem}
          >
            <Play />
            {busy ? "Starting…" : ran ? "Run again" : "Run test"}
          </button>
        )}
      </div>
      <form
        id="configure-run"
        onSubmit={(e) => {
          e.preventDefault();
          if (!problem) launch();
        }}
      >
        <fieldset disabled={active || busy}>
          <label>
            Algorithm
            <select
              value={c.algorithm}
              onChange={(e) => algorithm(e.target.value as Algorithm)}
            >
              {Object.entries(names).map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <div className="pair">
            {c.algorithm === "token-bucket" ? (
              <>
                {field("capacity", "Bucket capacity", 1, 500)}
                {field("refill_rate", "Refill (tokens/s)", 0.001, 500, 0.001)}
              </>
            ) : (
              <>
                {field("limit", "Request limit", 1, 500)}
                {field("window_seconds", "Window (s)", 1, 300)}
              </>
            )}
          </div>
          <h3>Traffic settings</h3>
          <div className="pair">
            {field("clients", "Clients", 1, 50)}
            {field("requests_per_client", "Requests / client", 1, 500)}
            {field("concurrency", "Concurrency", 1, 30)}
            {field("interval_ms", "Interval (ms)", 0, 60000)}
          </div>
          <label className="check">
            <input
              type="checkbox"
              checked={c.shared_key}
              onChange={(e) => change({ ...c, shared_key: e.target.checked })}
            />
            Share one limit across clients
          </label>
        </fieldset>
        {problem && <p role="alert">{problem}</p>}
        <div className="planned">
          <span>Planned requests</span>
          <b>{Number.isFinite(total) ? total : "—"}</b>
        </div>
      </form>
    </section>
  );
}

"use client";
import { useEffect, useState } from "react";
import {
  ArrowDownUp,
  Blocks,
  Check,
  CircleDot,
  Layers3,
  Network,
  PanelsTopLeft,
  Zap,
} from "lucide-react";
import { api, Config, Scenario } from "../lib/contracts";
import { useRun } from "../lib/use-run";
import Configuration from "./Configuration";
import { ActivityFeed, Results } from "./Results";

const cards = {
  basic: [PanelsTopLeft, "Fixed window", "Basic limiting"],
  burst: [Zap, "Token bucket", "Burst traffic"],
  rolling: [Layers3, "Sliding window", "Rolling window"],
  distributed: [Network, "Shared key", "Distributed clients"],
} as const;
export default function Playground() {
  const [catalog, setCatalog] = useState<Scenario[]>([]);
  const [preset, setPreset] = useState("basic");
  const [config, setConfig] = useState<Config | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  const live = useRun();
  useEffect(() => {
    const abort = new AbortController();
    api<Scenario[]>("scenarios", { signal: abort.signal })
      .then((data) => {
        if (!abort.signal.aborted) {
          setCatalog(data);
          setConfig((current) => current ?? data[0].config);
          setError("");
        }
      })
      .catch(() => {
        if (!abort.signal.aborted)
          setError("The scenario catalog is unavailable.");
      });
    return () => abort.abort();
  }, [retry]);
  const restored = live.run?.run_id;
  useEffect(() => {
    if (live.run) {
      setConfig(live.run.config);
      setPreset(live.run.scenario_id ?? "");
    }
    // Apply the immutable server configuration only when a different run arrives.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restored]);
  function choose(s: Scenario) {
    setConfig(s.config);
    setPreset(s.id);
    setError("");
  }
  async function launch() {
    if (!config || busy || live.active) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<{ run_id: string }>("tests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(preset ? { scenario_id: preset } : { config }),
      });
      live.select(result.run_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to start run.");
    } finally {
      setBusy(false);
    }
  }
  async function cancel() {
    setBusy(true);
    try {
      await api("tests/" + live.id, { method: "DELETE" });
    } catch {
      setError("Cancellation failed. Check the connection and try again.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="intro">
        <div>
          <h1>
            Traffic playground<span>.</span>
          </h1>
          <p>
            Send real API requests and see exactly where your rate limit kicks
            in.
          </p>
        </div>
        <div className="signal" aria-hidden="true">
          <span>
            <Blocks />
          </span>
          <i />
          <span>
            <ArrowDownUp />
          </span>
          <i />
          <span>
            <Network />
          </span>
        </div>
      </div>
      <section className="scenario-section">
        <h2>Demo scenarios</h2>
        <div className="scenarios">
          {catalog.map((s) => {
            const [Icon, algo, title] = cards[s.id as keyof typeof cards] ?? [
              CircleDot,
              s.config.algorithm,
              s.name,
            ];
            return (
              <button
                key={s.id}
                disabled={live.active || busy}
                aria-pressed={preset === s.id}
                className={"scenario " + (preset === s.id ? "selected" : "")}
                onClick={() => choose(s)}
                title={s.description}
              >
                <span className="cardtop">
                  <Icon />
                  {preset === s.id && <Check size={16} />}
                </span>
                <strong>{title}</strong>
                <small>{algo}</small>
              </button>
            );
          })}
        </div>
      </section>
      {error && (
        <p className="notice" role="alert">
          {error}{" "}
          {!catalog.length && (
            <button onClick={() => setRetry((r) => r + 1)}>
              Retry connection
            </button>
          )}
        </p>
      )}
      {live.notice && (
        <p className="notice" role="status">
          {live.notice}{" "}
          {live.expired && (
            <button onClick={() => live.select("")}>Dismiss</button>
          )}
        </p>
      )}
      {config ? (
        <>
          <div className="workspace">
            <Configuration
              config={config}
              active={live.active}
              busy={busy}
              ran={!!live.id}
              change={(c) => {
                setConfig(c);
                setPreset("");
                setError("");
              }}
              launch={launch}
              cancel={cancel}
            />
            <Results
              run={live.run}
              rows={live.entries}
              status={
                live.expired
                  ? "Expired"
                  : (live.run?.status ?? (live.id ? "Connecting" : "Idle"))
              }
              config={config}
              clear={() => live.select("")}
            />
          </div>
          <ActivityFeed key={live.id} rows={live.entries} />
        </>
      ) : (
        !error && <p role="status">Loading configuration…</p>
      )}
      <noscript>Enable JavaScript to configure and run traffic tests.</noscript>
    </>
  );
}

"use client";
import { useEffect, useState } from "react";
import { api, ApiError, Entry, Page, Run } from "./contracts";

export function useRun() {
  const [id, setId] = useState("");
  const [run, setRun] = useState<Run | null>(null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [notice, setNotice] = useState("");
  const [expired, setExpired] = useState(false);
  useEffect(() => {
    setId(sessionStorage.getItem("ratelab-run") || "");
  }, []);
  function select(next: string) {
    sessionStorage.setItem("ratelab-run", next);
    setRun(null);
    setEntries([]);
    setNotice("");
    setExpired(false);
    setId(next);
  }
  useEffect(() => {
    if (!id) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const signal = controller.signal;
    let rows: Entry[] = [];
    async function poll() {
      try {
        const data = await api<Run>("tests/" + id, { signal });
        while (rows.length < data.recorded) {
          const page = await api<Page>(
            `tests/${id}/requests?cursor=${rows.length}&limit=${Math.min(100, data.recorded - rows.length)}`,
            { signal },
          );
          if (!page.records.length) throw Error("Waiting for records");
          rows = rows.concat(page.records);
        }
        if (signal.aborted) return;
        setRun(data);
        setEntries(rows);
        setNotice("");
        if (["completed", "cancelled", "failed"].includes(data.status)) return;
      } catch (err) {
        if (signal.aborted) return;
        if (err instanceof ApiError && err.status === 404) {
          setExpired(true);
          setNotice(
            "This run has expired. Start another test to collect fresh results.",
          );
          return;
        }
        setNotice(
          "Connection interrupted. Retrying and preserving received records.",
        );
      }
      timer = setTimeout(poll, 1000);
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [id]);
  return {
    id,
    run,
    entries,
    notice,
    expired,
    select,
    active:
      !!id &&
      !expired &&
      (!run || run.status === "running" || run.status === "queued"),
  };
}

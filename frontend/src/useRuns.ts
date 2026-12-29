import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { cancelRun, getRun, listRuns } from "./api";
import { matchingExample } from "./exampleProblems";
import type { RunSnapshot, RunSummary, TopologyProblem } from "./types";

export function isActive(run: RunSummary) {
  return run.status === "queued" || run.status === "running";
}

function message(error: unknown) {
  return error instanceof Error ? error.message : "Unexpected request failure";
}

export type SavedLoad = TopologyProblem["loads"][number] | { kind: "multiple"; count: number };

// Keep lightweight labels for inspected versions only. Never retain result arrays here.
type HistoryRow = RunSummary & {
  converged?: boolean | null;
  setup?: {
    example?: string;
    target: number;
    limit: number;
    mesh: string;
    load: SavedLoad;
  };
};

function summary(run: RunSnapshot): HistoryRow {
  const { problem: { optimization, loads, mesh }, result, ...entry } = run;
  return {
    ...entry, converged: result?.converged ?? null,
    setup: {
      example: matchingExample(run.problem),
      target: optimization.volume_fraction, limit: optimization.max_iterations,
      mesh: mesh.element_counts.join(" × "),
      load: loads.length === 1 ? loads[0] : { kind: "multiple", count: loads.length },
    },
  };
}

// API timestamps include microseconds. Date.parse alone truncates the last three digits.
function subMillisecond(utc: string) {
  const fraction = utc.match(/\.(\d+)/)?.[1] ?? "";
  return Number(fraction.padEnd(6, "0").slice(3, 6));
}

// A list response can be older than an in-flight cancellation or a detail poll.
function latest(a: HistoryRow, b: HistoryRow) {
  if (a.created_at !== b.created_at) return b;
  if (isActive(a) !== isActive(b)) return isActive(a) ? b : a;
  if (a.cancel_requested !== b.cancel_requested) return a.cancel_requested ? a : b;
  const delta = Date.parse(a.updated_at) - Date.parse(b.updated_at) ||
    subMillisecond(a.updated_at) - subMillisecond(b.updated_at);
  if (delta) return delta > 0 ? a : b;
  if (a.status !== b.status) return a.status === "running" ? a : b;
  if (a.iteration !== b.iteration) return a.iteration > b.iteration ? a : b;
  return a.setup && !b.setup ? a : b;
}

type HistoryState = { ids: string[]; rows: Map<string, HistoryRow> };

function mergeRow(previous: HistoryRow | undefined, entry: HistoryRow) {
  if (!previous || previous.created_at !== entry.created_at) return entry;
  const current = latest(previous, entry);
  // The problem is immutable while this job advances. A new terminal version
  // must supply its own verdict on inspection.
  const setup = previous.setup ?? entry.setup;
  if (!current.setup && setup && (isActive(previous) || isActive(entry))) {
    return { ...current, setup };
  }
  return current;
}

function recordSnapshot(state: HistoryState, run: RunSnapshot, prepend = false) {
  const rows = new Map(state.rows);
  const id = run.run_id;
  rows.set(id, mergeRow(rows.get(id), summary(run)));
  const ids = prepend ? [id, ...state.ids.filter((key) => key !== id)] : state.ids;
  return { rows, ids };
}

export function useRuns() {
  const [history, setHistory] = useState<HistoryState>({ ids: [], rows: new Map() });
  const runs = history.ids.map((id) => history.rows.get(id)!);
  const [cursor, setCursor] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [snapshot, setDetail] = useState<RunSnapshot | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [loading, setLoading] = useState<"initial" | "more" | "refresh" | null>("initial");
  const [cancellations, setCancellations] = useState<Set<string>>(new Set());
  const [cancelError, setCancelError] = useState<{ id: string; message: string } | null>(null);
  const listRequest = useRef(0);
  // Object identity disambiguates two reads of the same ID across A → B → A.
  const selection = useRef<{ id: string; terminal: boolean } | null>(null);

  const loadList = useCallback(async (mode: "initial" | "more" | "refresh", after?: string) => {
    const token = ++listRequest.current;
    setLoading(mode);
    setListError(null);
    try {
      const page = after ? await listRuns(after) : await listRuns();
      if (listRequest.current !== token) return;
      setHistory((previous) => {
        const ids = new Set(mode === "more" ? previous.ids : []);
        const rows = new Map(previous.rows);
        for (const entry of page.items) {
          ids.add(entry.run_id);
          rows.set(entry.run_id, mergeRow(rows.get(entry.run_id), entry));
        }
        // Page membership must never determine the state of the selected job.
        for (const [id, row] of rows) {
          if (!ids.has(id) && !row.setup) rows.delete(id);
        }
        return { ids: Array.from(ids), rows };
      });
      setCursor(page.next_cursor);
    } catch (error) {
      if (listRequest.current === token) setListError(message(error));
    } finally {
      if (listRequest.current === token) setLoading(null);
    }
  }, []);

  useEffect(() => {
    void loadList("initial");
    return () => {
      listRequest.current++;
      selection.current = null;
    };
  }, [loadList]);

  const remember = useCallback((snapshot: RunSnapshot) => {
    setHistory((current) => recordSnapshot(current, snapshot));
  }, []);

  const loadDetail = useCallback(async (id: string, terminalExpected = false) => {
    const token = { id, terminal: false };
    selection.current = token;
    setSelectedId(id);
    setDetail(null);
    setDetailError(null);
    setCancelError(null);
    try {
      const next = await getRun(id);
      if (token !== selection.current) return;
      if (terminalExpected && isActive(next)) {
        throw new Error("The final record is not available yet. Try again.");
      }
      token.terminal = !isActive(next);
      setDetail(next);
      remember(next);
    } catch (error) {
      if (token === selection.current) setDetailError(message(error));
    }
  }, [remember]);

  // A list refresh may be the first response after a poll failed. Never offer
  // cancellation from the obsolete detail while fetching the final snapshot.
  const selectedRow = selectedId ? history.rows.get(selectedId) : undefined;
  const awaiting = snapshot && isActive(snapshot) && selectedRow && !isActive(selectedRow)
    ? selectedRow.run_id : null;
  const detail = useMemo(() => {
    if (!snapshot || !isActive(snapshot) || !selectedRow) return snapshot;
    if (!isActive(selectedRow)) return null;
    if (latest(snapshot, selectedRow) === snapshot) return snapshot;
    // The problem is immutable. Only progress fields may come from a newer active summary.
    const { iteration, status, cancel_requested, updated_at } = selectedRow;
    return { ...snapshot, iteration, status, cancel_requested, updated_at };
  }, [snapshot, selectedRow]);

  useEffect(() => {
    if (awaiting) void loadDetail(awaiting, true);
  }, [awaiting, loadDetail]);

  function select(id: string) {
    // The selected completed view owns the current camera and display threshold.
    if (snapshot?.run_id === id && snapshot.status === "succeeded" && snapshot.result &&
        !detailError && selectedRow?.status === snapshot.status &&
        selectedRow.created_at === snapshot.created_at && selectedRow.updated_at === snapshot.updated_at) return;
    return loadDetail(id);
  }

  function accept(run: RunSnapshot) {
    selection.current = { id: run.run_id, terminal: !isActive(run) };
    listRequest.current++;
    setLoading(null);
    setHistory((current) => recordSnapshot(current, run, true));
    setSelectedId(run.run_id);
    setDetail(run);
    setDetailError(null);
    setCancelError(null);
    setListError(null);
  }

  const cancelling = selectedId !== null && cancellations.has(selectedId);
  useEffect(() => {
    if (!detail || !isActive(detail) || cancelling || detailError) return;
    const token = selection.current;
    let ignored = false;
    const timeout = window.setTimeout(async () => {
      try {
        const next = await getRun(detail.run_id);
        if (ignored || !token || selection.current !== token) return;
        token.terminal = !isActive(next);
        setDetail(next);
        remember(next);
      } catch (error) {
        if (!ignored && selection.current === token) setDetailError(message(error));
      }
    }, 500);
    return () => {
      ignored = true;
      window.clearTimeout(timeout);
    };
  }, [detail, detailError, cancelling, remember]);

  async function cancel() {
    if (!detail || !isActive(detail) || detail.cancel_requested || cancelling) return;
    const id = detail.run_id;
    setCancellations((ids) => new Set(ids).add(id));
    setCancelError(null);
    try {
      const next = await cancelRun(id);
      remember(next);
      if (selection.current?.id === id && !selection.current.terminal) {
        // The server acknowledged this run, even if the user switched away
        // and back. Invalidate an older detail read still in flight.
        selection.current = { id, terminal: !isActive(next) };
        setDetail((current) => current && latest(current, next) === current ? current : next);
        setDetailError(null);
      }
    } catch (error) {
      // A cancellation belongs to the job, even across a change of view.
      // A late conflict must not clear a final result that has already arrived.
      if (selection.current?.id !== id || selection.current.terminal) return;
      if (error instanceof Error && "status" in error && error.status === 409) {
        await loadDetail(id, true);
      } else {
        setCancelError({ id, message: message(error) });
      }
    } finally {
      setCancellations((ids) => {
        const remaining = new Set(ids);
        remaining.delete(id);
        return remaining;
      });
    }
  }

  return {
    runs, cursor, loading, detail, selectedId, listError, detailError, cancelling,
    cancellationError: cancelError?.id === selectedId && !detail?.cancel_requested ? cancelError.message : null,
    accept, select, cancel,
    refresh: () => loadList("refresh"),
    more: () => cursor && loadList("more", cursor),
  };
}

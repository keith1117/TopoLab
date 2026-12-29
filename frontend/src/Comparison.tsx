import "./comparison.css";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

import { getRun } from "./api";
import { ComparisonResults } from "./ComparisonResults";
import { targetPercent } from "./displayNumbers";
import type { RunSnapshot } from "./types";
import { Icon } from "./Icon";
import { historyLoad, RunList, shortId } from "./RunList";
import { matchingExample } from "./exampleProblems";
import { finalStep, successConflict } from "./savedResult";
import { isActive, latest, outcomeConflict, withProgress, type useRuns } from "./useRuns";

export type Selection = [string | null, string | null];

type Pair = [string, string];
const key = "topolab.lastComparison.v1";

function asPair(ids: unknown): Pair | null {
  if (Array.isArray(ids) && ids.length === 2 && ids[0] !== ids[1] &&
      ids.every((id) => typeof id === "string" && /^[a-zA-Z0-9_-]{1,128}$/.test(id))) {
    return [ids[0], ids[1]];
  }
  return null;
}

export function useComparisonSelection() {
  const [selection, setSelection] = useState<Selection | null>(null);
  const [linkVersion, setLinkVersion] = useState(0);

  useEffect(() => {
    // A local link names exactly two records. Consume the fragment once so
    // closing, swapping or clearing the shortcut cannot revive an old pair.
    function openLink() {
      const [section, ...ids] = window.location.hash.split("/");
      const pair = section === "#compare" && asPair(ids);
      if (!pair) return;
      // Even the same link must replace a pair edited inside an open dialog.
      setLinkVersion((version) => version + 1);
      setSelection(pair);
      window.history.replaceState(window.history.state, "", "#history");
    }
    openLink();
    window.addEventListener("hashchange", openLink);
    return () => window.removeEventListener("hashchange", openLink);
  }, []);
  return [selection, setSelection, linkVersion] as const;
}

function readPair(): Pair | null {
  try {
    return asPair(JSON.parse(localStorage.getItem(key) ?? "null"));
  } catch {
    // Browsers may block storage. A broken bookmark never blocks history.
  }
  return null;
}

export function useLastComparison() {
  const [last, setLast] = useState(readPair);
  const [temporary, setTemporary] = useState(false);

  useEffect(() => {
    if (temporary) return;
    // Another tab may have changed the shortcut since this page opened.
    // Read the current order without disturbing a comparison in progress.
    function syncShortcut(event: StorageEvent) {
      if (event.key === key || event.key === null) setLast(readPair());
    }
    window.addEventListener("storage", syncShortcut);
    return () => window.removeEventListener("storage", syncShortcut);
  }, [temporary]);

  const save = useCallback((a: string, b: string) => {
    const pair: Pair = [a, b];
    setLast(pair);
    try {
      localStorage.setItem(key, JSON.stringify(pair));
      setTemporary(false);
    } catch {
      setTemporary(true);
    }
  }, []);

  function clear() {
    setLast(null);
    try {
      localStorage.removeItem(key);
    } catch {
      // No persistent storage is needed to clear this page's selection.
    }
  }

  return { last, temporary, save, clear };
}

// History stores only small labels. A disputed record never supplies a verdict.
function inspected(run: RunSnapshot) {
  return run.result && !finalStep(run) ? { ...run, result: null } : run;
}

function ShowSetups({ jobs, selection }: { jobs: ReturnType<typeof useRuns>; selection: Selection }) {
  const request = useRef<AbortController | null>(null);
  const [progress, setProgress] = useState("");
  const [failed, setFailed] = useState<Set<string>>(() => new Set());
  const [finished, setFinished] = useState(false);
  const unseen = jobs.runs.filter((run) => !run.setup && !selection.includes(run.run_id));
  const untried = unseen.filter((run) => !failed.has(run.run_id));
  const retrying = unseen.length > 0 && !untried.length;
  useEffect(() => () => request.current?.abort(), []);

  // List responses omit problem inputs. Fetch only on request, one record
  // at a time, and keep the actual pair selection separate and fresh.
  async function inspect() {
    if (request.current) {
      request.current.abort();
      request.current = null;
      setProgress("");
      return;
    }
    if (!unseen.length) return;
    const controller = new AbortController();
    request.current = controller;
    // A page of failed reads must not prevent inspecting later records.
    const batch = (retrying ? unseen : untried).slice(0, 10);
    if (retrying) setFailed(new Set());
    for (const [index, row] of batch.entries()) {
      setProgress(`${index + 1}/${batch.length}`);
      try {
        const run = await getRun(row.run_id, controller.signal);
        if (controller.signal.aborted) return;
        if (run.created_at === row.created_at) {
          jobs.remember(inspected(run));
          continue;
        }
      } catch {
        if (controller.signal.aborted) return;
      }
      setFailed((previous) => new Set(previous).add(row.run_id));
    }
    request.current = null;
    setFinished(true);
    setProgress("");
  }

  if (!unseen.length && !progress && !finished) return null;
  const label = progress ? `Stop · ${progress}` : !unseen.length ? "Setups shown"
    : retrying ? "Retry setups" : untried.length > 10 ? "Show 10 setups" : "Show setups";
  return (
    <button className="secondary" type="button" onClick={() => void inspect()} aria-live="polite"
      aria-disabled={!unseen.length && !progress}
      title={retrying ? "Some records could not be read. Try again or select a run for details."
        : "Read saved inputs without selecting runs or starting a calculation."}>
      {label}
    </button>
  );
}

function useRecord(id: string | null, jobs: ReturnType<typeof useRuns>) {
  const { detail, remember } = jobs;
  const [record, setRecord] = useState<RunSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const request = useRef<AbortController | null>(null);

  const read = useCallback((terminalExpected = false) => {
    setError(null);
    setPending(!!id);
    if (!id) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    void getRun(id, controller.signal).then((run) => {
      if (controller.signal.aborted) return;
      if (terminalExpected && isActive(run)) throw new Error("The final record is not available yet. Try again.");
      setRecord(run);
      remember(inspected(run));
    }).catch((err: unknown) => {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Request failed");
    }).finally(() => {
      if (!controller.signal.aborted) setPending(false);
    });
  }, [id, remember]);

  useEffect(() => {
    setRecord(null);
    read();
    return () => request.current?.abort();
  }, [read]);

  // History and both detail requests can finish in any order on a local link.
  const fetched = record?.run_id === id ? record : null;
  const current = fetched && isActive(fetched) && detail?.run_id === id &&
    detail.created_at === fetched.created_at && latest(fetched, detail) === detail ? detail : fetched;
  const row = id ? jobs.rowFor(id) : undefined;
  // A self-contradictory success already has a specific explanation and no
  // usable result. Otherwise reconcile it against the original summary.
  const run = current && row?.created_at === current.created_at && !successConflict(current)
    ? withProgress(current, row) : current;
  const needsFinal = !!current && isActive(current) && !run;
  const disputed = current && !isActive(current) && !run;

  useEffect(() => {
    if (needsFinal) read(true);
  }, [needsFinal, read]);

  return { run, error: error ?? (disputed && !pending ? outcomeConflict : null), pending, retry: () => read(needsFinal) };
}

export function Comparison({ jobs, initial, onClose, onViewed, onSelect }: {
  jobs: ReturnType<typeof useRuns>;
  initial: Selection;
  onClose: () => void;
  onSelect: (id: string) => void;
  onViewed: (a: string, b: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const [ids, setIds] = useState(initial);
  const [viewing, setViewing] = useState(!initial.includes(null));
  const [swapped, setSwapped] = useState(false);
  const first = useRecord(ids[0], jobs);
  const second = useRecord(ids[1], jobs);
  const [a, b] = swapped ? [second, first] : [first, second];
  const ordered: Selection = swapped ? [ids[1], ids[0]] : ids;

  const active = [a, b].filter(({ run }) => run && isActive(run));

  // A direct link starts both reads alongside history. Do not publish a
  // verdict or replace a shortcut before the initial summaries settle.
  const checkingHistory = jobs.loading === "initial";
  const idA = a.run?.run_id;
  const idB = b.run?.run_id;
  useEffect(() => {
    if (viewing && !checkingHistory && idA && idB) onViewed(idA, idB);
  }, [idA, idB, viewing, checkingHistory, onViewed]);

  useLayoutEffect(() => {
    const element = dialog.current;
    if (element && !element.open) {
      trigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      element.showModal();
    }
    title.current?.focus({ preventScroll: true });
  }, [viewing]);

  function toggle(id: string) {
    const next: Selection = [...ordered];
    const position = next.indexOf(id);
    if (position !== -1) next[position] = null;
    else if (!next[0]) next[0] = id;
    else if (!next[1]) next[1] = id;
    setIds(swapped ? [next[1], next[0]] : next);
  }

  function close() {
    dialog.current?.close();
    onClose();
    if (trigger.current?.isConnected && trigger.current !== document.body) {
      trigger.current.focus({ preventScroll: true });
    } else {
      document.getElementById("compare-runs")?.focus();
    }
  }

  return (
    <dialog ref={dialog} className={viewing ? "comparison viewing" : "comparison picking"}
      aria-labelledby="comparison-title" onCancel={(event) => { event.preventDefault(); close(); }}>
      <header className="panel-heading">
        <h2 id="comparison-title" ref={title} tabIndex={-1}><Icon name="compare" />Compare runs</h2>
        {!viewing && <ShowSetups key={JSON.stringify(ordered)} jobs={jobs} selection={ordered} />}
        {viewing && <button type="button" className="secondary" onClick={() => setViewing(false)}>Change runs</button>}
        {viewing && <button type="button" className="secondary" aria-label="Swap A and B" onClick={() => setSwapped(!swapped)}>
          <Icon name="swap" size={16} />Swap
        </button>}
        <button type="button" data-exit aria-label="Close comparison" onClick={close}>
          <Icon name="close" />
        </button>
      </header>
      {viewing ? (
        <div className="comparison-body">
          {[a, b].map(({ error, retry, run }, index) => {
            const letter = index ? "B" : "A";
            return error && <div className="notice" key={letter} role="alert">
              <div>
                <strong>Could not load {letter} · {ordered[index]}</strong>
                <p>{error}{run && " Showing the last known progress."}</p>
              </div>
              <button type="button" className="secondary" onClick={retry}>Retry {letter}</button>
            </div>;
          })}
          {a.run && b.run && checkingHistory ? <p className="loading" role="status">Checking run history…</p>
            : a.run && b.run ? <ComparisonResults runs={[a.run, b.run]}
            refreshing={active.some(({ pending }) => pending)}
            onRefresh={active.length ? () => active.forEach(({ retry }) => retry()) : undefined}
            onOpen={(id) => { close(); onSelect(id); }} />
            : !a.error && !b.error && <p className="loading" role="status">Loading results…</p>}
        </div>
      ) : <>
        <p className="pick-instructions">
          {jobs.runs.length < 2 && !jobs.cursor && ids.includes(null)
            ? "You need two saved runs. Submit another setup to compare results."
            : ids.includes(null) ? "Select two saved runs. A is the reference for B."
            : "Ready to compare. To change a run, remove A or B first."}
        </p>
        <div className="pick-slots">
          {ordered.map((id, index) => {
            const { run, error } = index ? b : a;
            const label = index === 0 ? "A" : "B";
            return <div key={label} role="group" aria-label={`Run ${label}`}>
              <span className="pair-letter">{label}</span>
              {id ? <>
                <div className="picked">
                  <strong>{run && (matchingExample(run.problem) ?? "Saved run")} <code title={id}>{shortId(id)}</code></strong>
                  <span>{run ? `${targetPercent(run.problem.optimization.volume_fraction)} · ${run.problem.loads.length === 1
                    ? historyLoad(run.problem.loads[0]) : run.problem.loads.length + " loads"}` : error || "Loading…"}</span>
                </div>
                <button type="button" aria-label={`Remove ${label}`} onClick={() => toggle(id)}>
                  <Icon name="close" size={16} />
                </button>
              </> : <span>{index === 0 ? "Choose a reference" : "Choose a second run"}</span>}
            </div>;
          })}
        </div>
        {jobs.listError && <div className="notice" role="alert">
          <p>{jobs.listError}</p>
          {!jobs.cursor && <button type="button" className="secondary" disabled={!!jobs.loading}
            onClick={() => void jobs.refresh()}>Retry history</button>}
        </div>}
        <RunList jobs={jobs} selection={ordered} onSelect={toggle} />
        <footer>
          <span aria-live="polite">{ids.filter(Boolean).length} of 2 selected</span>
          <button type="button" className="primary" disabled={ids.includes(null)} onClick={() => setViewing(true)}>
            View comparison <Icon name="arrow" size={16} />
          </button>
        </footer>
      </>}
    </dialog>
  );
}

import { useRef, useState, type KeyboardEvent, type MouseEvent } from "react";

import { createRun } from "./api";
import { Comparison, useComparisonSelection, useLastComparison, type Selection } from "./Comparison";
import { ConvergenceVisualization } from "./ConvergenceVisualization";
import { DensityVisualization } from "./DensityVisualization";
import { densityReading, targetPercent } from "./displayNumbers";
import { matchingExample, reference } from "./exampleProblems";
import { Icon } from "./Icon";
import { IterationNotice } from "./IterationNotice";
import { ModelPreview } from "./ModelPreview";
import { defaults, problemFromValues } from "./problemForm";
import { directionName, savedInputs } from "./savedInputs";
import { wasInterrupted } from "./savedResult";
import { RunList, runState, shortId, StatusBadge, timestamp } from "./RunList";
import { RunSubmissionForm } from "./RunSubmissionForm";
import { isActive, useRuns } from "./useRuns";
import type { RunSnapshot, TopologyProblem } from "./types";

type Workspace = ReturnType<typeof useRuns>;

export function App() {
  const jobs = useRuns();
  const [draft, setDraft] = useState<TopologyProblem | null>(() => problemFromValues(defaults));
  const [showModel, setShowModel] = useState(true);
  const [busy, setBusy] = useState(false);
  const recent = useLastComparison();
  const [comparison, setComparison, linkVersion] = useComparisonSelection();
  const guide = useRef<HTMLDialogElement>(null);
  const viewer = useRef<HTMLElement>(null);
  const lastTransition = useRef<{ x: number; y: number; time: number } | null>(null);

  // A moving view can put Submit under the pointer. Some touch devices
  // report two separate clicks, so also check for a rapid tap in place.
  function repeatedClick(event: MouseEvent) {
    const last = lastTransition.current;
    if (!last || event.detail === 0) return false;
    const withinTap = event.timeStamp - last.time < 350 &&
      Math.hypot(event.clientX - last.x, event.clientY - last.y) <= 10;
    return event.detail > 1 || withinTap;
  }

  function revealRun() {
    setShowModel(false);
    // Only an explicit open or submission moves focus. Background polling must not.
    requestAnimationFrame(() => {
      const panel = viewer.current;
      const tab = panel?.querySelector<HTMLButtonElement>('#result-tab[aria-selected="true"]');
      if (!panel || !tab) return;
      tab.focus({ preventScroll: true });
      if (window.matchMedia?.("(max-width: 980px)")?.matches || panel.getBoundingClientRect().top < 0) {
        panel.scrollIntoView?.({ block: "start" });
      }
    });
  }

  function openRun(id: string) {
    void jobs.select(id);
    revealRun();
  }

  async function submitProblem(problem: TopologyProblem) {
    setBusy(true);
    try {
      const created = await createRun(problem);
      jobs.accept(created);
      revealRun();
      return created;
    } finally {
      setBusy(false);
    }
  }

  const run = jobs.detail;
  const result = run?.status === "succeeded" ? run.result : null;
  const captions = viewCaptions(draft, jobs);
  const hasHistory = jobs.runs.length > 0 || !!jobs.cursor;
  const initial = jobs.loading === "initial";
  const connection = jobs.listError ? "History offline" : jobs.detailError ? "Updates paused"
    : initial ? "Connecting" : "API connected";

  return (
    <>
      <header className="app-header">
        <div className="topbar">
          <div className="brand">
            <img src="/favicon.svg" width="32" height="32" alt="" />
            <strong>TopoLab</strong>
            <h1>Optimization workspace</h1>
          </div>
          <div className="header-actions">
            <span className={`connection ${jobs.listError || jobs.detailError ? "offline" : initial ? "checking" : ""}`}>
              {connection}
            </span>
            <button className="secondary" type="button" onClick={() => guide.current?.showModal()}>
              <Icon name="guide" size={17} />Quick guide
            </button>
          </div>
        </div>
      </header>
      <nav className="mobile-nav" aria-label="Workspace sections">
        <a href="#setup">Inputs</a>
        <a href="#viewer">Viewer</a>
        <a href="#history">History</a>
        {!showModel && result && <a href="#curves">Curves</a>}
      </nav>

      <main className="workspace"
        onMouseDownCapture={(event) => {
          if (repeatedClick(event)) event.preventDefault();
        }}
        onClickCapture={(event) => {
          if (repeatedClick(event)) {
            event.stopPropagation();
            event.preventDefault();
            return;
          }
          lastTransition.current = event.detail === 1 && event.target instanceof Element &&
            event.target.closest("#history .run-row, .last-pair button, .beam-examples button, .comparison [data-exit]")
            ? { x: event.clientX, y: event.clientY, time: event.timeStamp }
            : null;
        }}>
        <div className="setup-column">
          <RunSubmissionForm
            disabled={initial}
            onPreview={(problem) => { setDraft(problem); setShowModel(true); }}
            onSubmitProblem={submitProblem}
            busy={busy}
          />
        </div>
        <section id="viewer" className="card viewer" aria-label="Model and result" ref={viewer}>
          <ViewTabs
            showModel={showModel}
            onSelect={setShowModel}
            draftLabel={captions.draft}
            runLabel={captions.result}
          />
          <div role="tabpanel" id="model-panel" aria-labelledby="model-tab" hidden={!showModel}>
            {draft && (
              <p className="preview-note">
                <Icon name="cube" size={17} />
                <span>The blue grid shows the available space. Submit to see where the material goes.</span>
              </p>
            )}
            <ModelPreview problem={draft} />
          </div>
          <div role="tabpanel" id="result-panel" aria-labelledby="result-tab" hidden={showModel}>
            {!jobs.selectedId ? (
              <div className="result-empty">
                <Icon name="layers" size={30} />
                <h2>{initial ? "Loading history…" : hasHistory ? "Choose a run" : jobs.listError ? "History unavailable" : "No result yet"}</h2>
                <p>{hasHistory
                  ? "Open a saved run or submit the model to calculate a new result."
                  : jobs.listError ? "Try loading your history again to see saved results."
                  : "Check the model inputs and submit an optimization to see the result here."}</p>
                <div>
                  {(hasHistory || jobs.listError) && <a className="secondary" href="#history">Open run history</a>}
                  <a className="link-button" href="#setup" onClick={() => setShowModel(true)}>Go to inputs</a>
                </div>
              </div>
            ) : (
              <>
                <header className="panel-heading">
                  <h2><Icon name="cube" />{result ? "3D density" : "Run detail"}</h2>
                  {run && <StatusBadge run={run} converged={result?.converged} detail />}
                </header>
                {jobs.detailError && (
                  <ErrorNotice title={run ? "Updates paused" : "Could not load detail"}
                    message={jobs.detailError} retry={() => void jobs.select(jobs.selectedId!)} />
                )}
                {run ? (
                  <RunDetail key={run.run_id} run={run} jobs={jobs} busy={busy}
                    visible={!showModel} onSubmitProblem={submitProblem} onCompare={() => setComparison([run.run_id, null])} />
                ) : !jobs.detailError && <p className="loading" role="status">Loading run…</p>}
              </>
            )}
          </div>
        </section>

        <History jobs={jobs} recent={recent} onCompare={setComparison} onSelect={openRun} />

        {!showModel && run && result && (
          <section id="curves" className="card curves" aria-labelledby="convergence-title">
            <header className="panel-heading">
              <h2 id="convergence-title"><Icon name="chart" />Convergence history</h2>
              <a className="link-button" href="#viewer">Back to result</a>
            </header>
            <ConvergenceVisualization
              key={run.run_id}
              history={result.history}
              targetVolumeFraction={run.problem.optimization.volume_fraction}
              convergenceTolerance={run.problem.optimization.convergence_tolerance}
            />
          </section>
        )}
        {comparison && <Comparison key={linkVersion} jobs={jobs} initial={comparison}
          onViewed={recent.save} onSelect={openRun} onClose={() => setComparison(null)} />}
      </main>
      <dialog className="guide" ref={guide} aria-labelledby="guide-title">
        <header className="panel-heading">
          <h2 id="guide-title"><Icon name="guide" />Quick guide</h2>
          <button type="button" aria-label="Close guide" onClick={() => guide.current?.close()}><Icon name="close" /></button>
        </header>
        <ol>
          <li><strong>Try a beam example</strong>
            Open Beam examples in Problem inputs. Review the changes and choose Load example.
            The examples allow {reference.maxIterations} steps. Reset restores the standard {defaults.maxIterations}-step limit.</li>
          <li><strong>Set the material budget</strong>
            The default beam has a budget of 30% of its full volume. Enter 0.3 or 30% to set the same budget. The solver can spread that material across many cells.</li>
          <li><strong>Model setup</strong>
            The blue grid is the whole design space. The striped face stays fixed. Orange arrows show which way the force acts. Drag the grid to rotate it.</li>
          <li><strong>Submit an optimization</strong>
            Each iteration is one step of the search for a stiffer layout. You can request a stop between steps. A finer grid costs more memory and time.</li>
          <li><strong>Optimization result</strong>
            Darker blue indicates denser material. Raise the density threshold to hide less dense cells. This leaves the saved design and its compliance unchanged.</li>
          <li><strong>Check convergence</strong>
            Open a completed run to check whether the layout settled. “Not converged” means it may still change. At the step limit, use Increase limit to start a separate run.</li>
          <li><strong>Compare saved runs</strong>
            In Run history, choose Compare runs. Use Show setups to identify unfamiliar runs.
            Select the reference first, then a second run and choose View comparison.
            Try Reference beam against More material. With Side load, compare the shapes only.</li>
        </ol>
        <p>Editing Problem inputs returns to the draft. Switch back to Optimization result to revisit your selection. Run info shows its saved inputs.</p>
      </dialog>
    </>
  );
}

function resultCaption({ detail, selectedId, detailError }: Workspace) {
  if (!selectedId) return "No run selected";
  if (!detail) return detailError ? "Unavailable" : "Loading…";
  if (detail.status === "succeeded") return `Saved target ${targetPercent(detail.problem.optimization.volume_fraction)}`;
  if (detail.status === "running" && !detail.cancel_requested) return `Running · step ${detail.iteration}`;
  return runState(detail).label;
}

function signedLoadDirection(problem: TopologyProblem) {
  const [load] = problem.loads;
  if (problem.loads.length !== 1 || load.kind !== "face") return;
  return (load.total < 0 ? "−" : "+") + directionName(load.direction);
}

function viewCaptions(draft: TopologyProblem | null, jobs: Workspace) {
  const saved = jobs.detail;
  const target = draft && targetPercent(draft.optimization.volume_fraction);
  if (draft && saved?.status === "succeeded" &&
      draft.optimization.volume_fraction === saved.problem.optimization.volume_fraction) {
    const draftLoad = signedLoadDirection(draft);
    const savedLoad = signedLoadDirection(saved.problem);
    if (draftLoad && savedLoad && draftLoad !== savedLoad) {
      return { draft: `Draft ${target} · ${draftLoad}`, result: `Saved ${target} · ${savedLoad}` };
    }
  }
  return { draft: target ? `Draft target ${target}` : "Check inputs", result: resultCaption(jobs) };
}

function ViewTabs({ showModel, onSelect, draftLabel, runLabel }: {
  showModel: boolean;
  onSelect: (model: boolean) => void;
  draftLabel: string;
  runLabel: string;
}) {
  const model = useRef<HTMLButtonElement>(null);
  const result = useRef<HTMLButtonElement>(null);

  function navigate(event: KeyboardEvent<HTMLDivElement>) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const nextModel = event.key === "Home" || (event.key !== "End" && !showModel);
    onSelect(nextModel);
    (nextModel ? model : result).current?.focus();
  }

  return (
    <div className="view-tabs" role="tablist" aria-label="Workspace view" onKeyDown={navigate}>
      <button ref={model} id="model-tab" role="tab" type="button" aria-selected={showModel}
        tabIndex={showModel ? 0 : -1} aria-controls="model-panel" aria-labelledby="model-label"
        aria-describedby="model-caption" onClick={() => onSelect(true)}>
        <span aria-hidden="true">1</span>
        <span><strong id="model-label">Model setup</strong><small aria-hidden="true" id="model-caption">{draftLabel}</small></span>
      </button>
      <button ref={result} id="result-tab" role="tab" type="button" aria-selected={!showModel}
        tabIndex={showModel ? -1 : 0} aria-controls="result-panel" aria-labelledby="result-label"
        aria-describedby="result-caption" onClick={() => onSelect(false)}>
        <span aria-hidden="true">2</span>
        <span><strong id="result-label">Optimization result</strong><small aria-hidden="true" id="result-caption">{runLabel}</small></span>
      </button>
    </div>
  );
}

function History({ jobs, onSelect, onCompare, recent }: {
  jobs: Workspace;
  onCompare: (pair: Selection) => void;
  onSelect: (id: string) => void;
  recent: ReturnType<typeof useLastComparison>;
}) {
  const { last, temporary, clear } = recent;
  function caption(id: string) {
    const setup = jobs.runs.find((run) => run.run_id === id)?.setup;
    return setup?.example ?? shortId(id);
  }
  const { runs, loading, listError } = jobs;
  const active = runs.filter(isActive).length;
  const finished = runs.filter((r) => r.status === "succeeded").length;
  return (
    <section className="card history" id="history" aria-labelledby="history-title">
      <header className="panel-heading">
        <h2 id="history-title"><Icon name="history" />Run history</h2>
        <span className="count" title="Loaded runs">{runs.length}</span>
        {runs.length > 0 && (
          <div className="summary" aria-label="Loaded run totals">
            <span>{active} active</span>
            <span>{finished} completed</span>
            <span>{runs.length - active - finished} cancelled or failed</span>
          </div>
        )}
        {runs.length > 0 && <button id="compare-runs" className="secondary" type="button" aria-haspopup="dialog" onClick={() => onCompare([null, null])}>
          <Icon name="compare" size={16} />Compare runs
        </button>}
        <button className="link-button" type="button" onClick={() => void jobs.refresh()}
          aria-label="Refresh runs" disabled={!!loading}>
          <Icon name="refresh" size={15} />{loading === "refresh" ? "Refreshing" : "Refresh"}
        </button>
      </header>
      {last && <div className="last-pair">
        <button type="button" className="link-button" aria-haspopup="dialog" onClick={() => onCompare(last)}>
          <Icon name="compare" size={16} />Reopen comparison
        </button>
        <span title={last[0]}>A · {caption(last[0])}</span><span title={last[1]}>B · {caption(last[1])}</span>
        {temporary && <small>Available until this page reloads.</small>}
        <button type="button" onClick={clear} aria-label="Clear comparison shortcut"
          title="Clear shortcut and keep both saved runs"><Icon name="close" size={16} /></button>
      </div>}
      {listError && <ErrorNotice title="Could not load runs" message={listError}
        retry={() => void jobs.refresh()} />}
      {loading === "initial" ? (
        <p className="loading" role="status">Loading runs…</p>
      ) : !runs.length && !jobs.cursor && !listError ? (
        <div className="empty-history">
          <span><Icon name="history" size={23} /></span>
          <div><h3>No runs yet</h3><p>Submit an optimization to see its progress and results here.</p></div>
        </div>
      ) : (runs.length > 0 || !!jobs.cursor) && (
        <RunList jobs={jobs} onSelect={onSelect} />
      )}
    </section>
  );
}

function RunDetail({ run, jobs, busy, visible, onSubmitProblem, onCompare }: {
  run: RunSnapshot;
  jobs: Workspace;
  busy: boolean;
  visible: boolean;
  onCompare: () => void;
  onSubmitProblem: (problem: TopologyProblem) => Promise<RunSnapshot>;
}) {
  const { cancelling, cancellationError } = jobs;
  const { result, status, problem } = run;
  const example = matchingExample(problem);
  const interrupted = wasInterrupted(run);
  const last = result?.history.at(-1);
  const change = last && densityReading(last.density_change, problem.optimization.convergence_tolerance);
  const active = isActive(run);
  const pending = active && run.cancel_requested;
  return (
    <>
      <details className="run-info">
        <summary>
          <span className="identity">
            {example && <strong className="example-match" title="Saved inputs match this example">
              <span className="sr-only">Matches example </span>{example}<span className="sr-only">. Run ID </span>
            </strong>}
            <code title={run.run_id}>{run.run_id}</code>
          </span>
          <span>Run info</span><Icon name="chevron" size={15} />
        </summary>
        <dl aria-label="Saved run inputs and timing">
          <div><dt>Created</dt><dd>{timestamp(run.created_at)}</dd></div>
          <div><dt>Last update</dt><dd>{timestamp(run.updated_at)}</dd></div>
          {savedInputs(problem).map(({ id, label, value }) =>
            <div key={id}><dt>{label}</dt><dd>{value}</dd></div>)}
          {interrupted && <div className="solver-message"><dt>Solver message</dt><dd>{run.error}</dd></div>}
        </dl>
      </details>
      {interrupted ? (
        <ErrorNotice title="Calculation interrupted" message={example
          ? `This run cannot resume. To start over, load ${example} from Beam examples, then submit a new run.`
          : "This run cannot resume. Check Run info before starting a new run. The form may have different inputs."} />
      ) : run.error && <ErrorNotice title="Solver message" message={run.error} />}
      {status === "succeeded" && result ? (
        <>
          {result.converged === false && (
            <IterationNotice run={run} busy={busy} onSubmitProblem={onSubmitProblem} />
          )}
          <DensityVisualization active={visible} density={result.physical_density} mesh={problem.mesh} />
          <dl className="result-stats">
            <div><dt>Compliance (N·m)</dt><dd>{formatNumber(result.compliance)}</dd></div>
            <div><dt>Final material</dt>
              <dd>{last ? `${(last.volume_fraction * 100).toFixed(2)}% volume` : "Unavailable"}</dd>
            </div>
            <div><dt>Iterations</dt><dd>{run.iteration.toLocaleString()}</dd></div>
            <div><dt>Convergence</dt>
              {typeof result.converged === "boolean"
                ? <dd className={result.converged ? "positive" : "warning"}>{runState(run, result.converged).label}</dd>
                : <dd>Unavailable</dd>}
            </div>
          </dl>
          <p className="result-hint">
            For the same beam, supports and load, lower compliance means a stiffer design.
          </p>
          <div className="curve-link">
            <span>{change
              ? `Density change ${change.value} · ${change.note}`
              : "Density change unavailable"}</span>
            <button type="button" className="link-button" aria-label="Compare with another run"
              aria-haspopup="dialog" onClick={onCompare}><Icon name="compare" size={16} />Compare</button>
            <a className="link-button" href="#curves"><Icon name="chart" size={16} />View curves</a>
          </div>
        </>
      ) : (
        <div className="progress-stage">
          <div className="progress-content">
            <h3>{active ? pending ? "Stopping at an iteration boundary" : "Result pending"
              : status === "failed" ? "Run failed without a result"
              : status === "cancelled" ? "Run was cancelled" : "No result available"}</h3>
            <p role="status">Iteration {run.iteration.toLocaleString()} of {problem.optimization.max_iterations.toLocaleString()} maximum</p>
            {active && (
              <>
                <progress value={run.iteration} max={problem.optimization.max_iterations} aria-label="Iterations against limit" />
                <p>{status === "queued" ? "Waiting for a solver to become available."
                  : "The solver checks for cancellation between iterations."}</p>
                <button className="secondary" type="button" disabled={cancelling || pending}
                  onClick={() => void jobs.cancel()}>
                  <Icon name="stop" size={13} />
                  {cancelling ? "Requesting cancellation…" : pending ? "Cancellation requested" : "Cancel run"}
                </button>
                {cancellationError && <ErrorNotice title="Could not cancel run" message={cancellationError} />}
              </>
            )}
          </div>
        </div>
      )}
    </>
  );
}

function ErrorNotice({ title, message, retry }: { title: string; message: string; retry?: () => void }) {
  return (
    <div className="notice" role="alert">
      <div><strong>{title}</strong><p>{message}</p></div>
      {retry && <button type="button" className="secondary" onClick={retry}>Try again</button>}
    </div>
  );
}

function formatNumber(value: number) {
  if (value === 0) return "0";
  if (Math.abs(value) >= 0.01 && Math.abs(value) < 10_000) {
    return value.toLocaleString("en-US", { maximumSignificantDigits: 6 });
  }
  return value.toExponential(3);
}

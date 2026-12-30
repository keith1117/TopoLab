import { useMemo, useState } from "react";

import { DEFAULT_THRESHOLD, densityGradient, DensityThreshold, DensityVisualization } from "./DensityVisualization";
import { Icon } from "./Icon";
import { matchingExample } from "./exampleProblems";
import { linkedViews } from "./linkedViews";
import { runState, shortId, timestamp } from "./RunList";
import { targetPercent } from "./displayNumbers";
import { directionName, inputChanges } from "./savedInputs";
import { finalStep, successConflict, wasInterrupted } from "./savedResult";
import type { RunSnapshot } from "./types";

function forceDirection({ loads }: RunSnapshot["problem"]) {
  if (loads.length !== 1) return;
  const load = loads[0];
  const value = load.kind === "face" ? load.total : load.magnitude;
  return (value < 0 ? "−" : "+") + directionName(load.direction);
}

function missingReason(run: RunSnapshot) {
  switch (run.status) {
    case "cancelled": return "Cancelled before a result was saved";
    case "failed":
      if (wasInterrupted(run)) return "Calculation interrupted. Open this run to review its saved inputs.";
      return run.error || "The solver stopped without a result";
    case "queued": return run.cancel_requested ? "Cancellation requested" : "Waiting for the solver";
    case "running": return run.cancel_requested ? "Cancellation requested" : "Calculation in progress";
    case "succeeded": return successConflict(run) ?? (run.result ? undefined : "No saved result");
  }
}

// Only use measurements from the same final step. Never substitute the target
// for achieved volume or infer convergence from a completed job.
function finalValues(run: RunSnapshot) {
  const final = finalStep(run);
  return {
    issue: missingReason(run) ?? (final ? undefined : "Some final values are unavailable or inconsistent."),
    target: run.problem.optimization.volume_fraction,
    volume: final?.volume_fraction,
    compliance: final?.compliance,
    converged: final ? run.result?.converged : undefined,
    density: final?.physical_density,
    iteration: run.iteration,
    status: runState(run).label,
  };
}

type Values = ReturnType<typeof finalValues>;

function responseTitle(a: number, b: number) {
  if (a <= 0 || b <= 0) return "A relative change needs two positive compliance values";
  if (a === b) return "The two runs have equal compliance";
  const percentage = Math.abs((b - a) / a * 100);
  if (!Number.isFinite(percentage)) return "A relative change is outside the display range";
  const direction = b < a ? "lower" : "higher";
  if (percentage < 0.1) return `B’s compliance is ${direction} by less than 0.1%`;
  const value = b < a && percentage >= 99.95 ? "over 99.9" : Number(percentage.toFixed(1));
  return `B has ${value}% ${direction} compliance than A`;
}

function summary(a: Values, b: Values) {
  if (!a.converged || !b.converged || a.compliance === undefined || b.compliance === undefined ||
      a.volume === undefined || b.volume === undefined) return;
  const points = (b.volume - a.volume) * 100;
  const quantity = Number(Math.abs(points).toFixed(2));
  const change = quantity ? `B uses ${quantity} percentage point${quantity === 1 ? "" : "s"} ${points > 0 ? "more" : "less"} material. ` : "";
  return {
    title: responseTitle(a.compliance, b.compliance),
    note: change + (a.compliance && b.compliance
      ? "Lower compliance means a stiffer design under the same load." : "Check the load and supports in each run."),
  };
}

function materialText(a: Values, b: Values) {
  const extraDigit = a.volume !== undefined && b.volume !== undefined &&
    Math.abs((a.volume - b.volume) * 100) >= 0.005 &&
    (a.volume * 100).toFixed(2) === (b.volume * 100).toFixed(2);
  return ({ volume }: Values) => volume === undefined ? "Unavailable" : (volume * 100).toFixed(extraDigit ? 3 : 2) + "%";
}

function complianceText(a: Values, b: Values) {
  const compact = (value?: number) => value === undefined ? "Unavailable" : String(Number(value.toPrecision(6)));
  const showExact = a.compliance !== b.compliance && compact(a.compliance) === compact(b.compliance);
  return (v: Values) => showExact ? String(v.compliance) : compact(v.compliance);
}

export function ComparisonResults({ runs, onOpen, onRefresh, refreshing }: {
  runs: [RunSnapshot, RunSnapshot];
  onOpen: (id: string) => void;
  onRefresh?: () => void;
  refreshing: boolean;
}) {
  const [plots, setPlots] = useState(0);
  const [views] = useState(() => linkedViews(setPlots));
  const [threshold, setThreshold] = useState(DEFAULT_THRESHOLD);
  const a = useMemo(() => finalValues(runs[0]), [runs[0]]);
  const b = useMemo(() => finalValues(runs[1]), [runs[1]]);
  const [problemA, problemB] = [runs[0].problem, runs[1].problem];
  const changes = useMemo(() => inputChanges(problemA, problemB), [problemA, problemB]);
  const sameGrid = !changes.some(({ id }) => id === "dimensions" || id === "mesh");
  const left = a.density;
  const right = b.density;
  const common = sameGrid && !a.issue && !b.issue && left && right
    ? left.reduce((count, value, i) => count + Number(value >= threshold && right[i] >= threshold), 0) : undefined;
  const differentSetup = changes.some(({ id }) => id !== "target");
  const provisional = a.converged === false && b.converged === false ? "Neither run has converged"
    : a.converged === false ? "Run A has not converged" : b.converged === false ? "Run B has not converged" : null;
  const directionA = forceDirection(problemA);
  const directionB = forceDirection(problemB);
  const directions = directionA && directionB && directionA !== directionB
    ? `The force acts on A along ${directionA} and B along ${directionB}. ` : "";
  const insight = a.issue || b.issue ? {
    title: "Final results are incomplete",
    note: provisional ? `${provisional}. The layout may still change.`
      : "Check the affected run below. Choose two runs with complete results to compare stiffness.",
  } : provisional ? {
    title: provisional,
    note: "The layout may still change. Check both runs for convergence before interpreting the differences.",
  } : differentSetup ? {
    title: changes.length > 1 ? "Several inputs changed"
      : changes[0].id === "load" ? "The load changed" : `${changes[0].label} changed`,
    note: directions + "Compare the layouts. Different inputs make a stiffness ranking unreliable.",
  } : summary(a, b);
  const metrics: [string, (value: Values) => string][] = [
    ["Material target", (v) => targetPercent(v.target)],
    ["Final material", materialText(a, b)],
    ["Compliance (N·m)", complianceText(a, b)],
    ["Iterations", (v) => String(v.iteration)],
    ["Run status", (v) => v.status],
    ["Convergence", (v) => v.converged === undefined ? "Unavailable" : v.converged ? "Converged" : "Not converged"],
  ];
  if (changes.some(({ id }) => id === "target")) metrics.shift();
  return (
    <>
      {insight && <div className={a.issue || b.issue || provisional ? "comparison-summary caution" : "comparison-summary"} aria-live="polite">
        <h3>{insight.title}</h3>
        <p>{insight.note}</p>
        {onRefresh && <button type="button" className="secondary"
          aria-busy={refreshing} aria-disabled={refreshing} onClick={refreshing ? undefined : onRefresh}>
          {refreshing ? "Refreshing…" : "Refresh active runs"}
        </button>}
      </div>}
      <div className="pair-layouts">
        {runs.map((run, i) => {
          const values = i === 0 ? a : b;
          const label = i === 0 ? "A" : "B";
          return (
            <section key={run.run_id} aria-label={`Run ${label}`}>
              <div className="layout-title">
                <span className="pair-letter">{label}</span>
                <div>
                  <h3>{matchingExample(run.problem) ?? "Saved run"} · {targetPercent(run.problem.optimization.volume_fraction)}</h3>
                  <code title={run.run_id}>{shortId(run.run_id)}</code>
                </div>
                {(!values.issue || run.status !== "succeeded") && <button type="button" className="link-button"
                  data-exit aria-label={`Open run ${label}`}
                  onClick={() => onOpen(run.run_id)}>Open</button>}
              </div>
              <div className="layout-figure">
                {values.issue && <p className="layout-issue">{values.issue}</p>}
                {values.density &&
                  <DensityVisualization active mesh={run.problem.mesh}
                    density={values.density} views={views} sharedThreshold={threshold} />}
              </div>
            </section>
          );
        })}
      </div>
      {(a.density || b.density) && <div className={plots ? "linked-views" : "linked-views vacant"}
        aria-hidden={!plots} role="group" aria-label="Layout views">
        <span>{plots === 2 ? "Drag either layout to rotate both" : "Drag to rotate"}</span>
        <div className="view-actions">
          <button type="button" onClick={() => views.face("front")}>Front</button>
          <button type="button" onClick={() => views.face("top")}>Top</button>
          <button type="button" onClick={() => views.face("end")}>End</button>
          <button type="button" onClick={() => views.face("home")} aria-label="Reset views">
            <Icon name="reset" size={15} />Reset
          </button>
        </div>
        <span className="density-key">Density 0 <span style={{ background: densityGradient }} /> 1</span>
      </div>}
      {(a.density || b.density) &&
        <DensityThreshold shared threshold={threshold} onChange={setThreshold}>
          {common !== undefined && <span className="overlap" aria-live="polite">
            Visible in both · {common.toLocaleString()} of {left?.length.toLocaleString()} cells
          </span>}
          {!sameGrid && <span className="overlap">Different grids · each view is scaled to fit</span>}
        </DensityThreshold>}
      {changes.length > 0 && <table aria-label="Changed inputs">
        <thead><tr><th scope="col">Changed inputs</th><th scope="col">A</th><th scope="col">B</th></tr></thead>
        <tbody>{changes.map(({ id, label, left, right }) =>
          <tr key={id}><th scope="row">{label}</th><td>{left}</td><td>{right}</td></tr>)}</tbody>
      </table>}
      <table aria-label="Saved results">
        <thead><tr><th scope="col">Saved results</th><th scope="col">A</th><th scope="col">B</th></tr></thead>
        <tbody>{metrics.map(([label, format]) =>
          <tr key={label}><th scope="row">{label}</th><td>{format(a)}</td><td>{format(b)}</td></tr>)}</tbody>
      </table>
      <details className="pair-records">
        <summary>Run IDs and dates <Icon name="chevron" size={15} /></summary>
        <table aria-label="Run IDs and dates">
          <thead><tr><th scope="col">Record</th><th scope="col">A</th><th scope="col">B</th></tr></thead>
          <tbody>
            <tr><th scope="row">Run ID</th>{runs.map((r) => <td key={r.run_id}><code>{r.run_id}</code></td>)}</tr>
            <tr><th scope="row">Created</th>{runs.map((r) => <td key={r.run_id}>{timestamp(r.created_at)}</td>)}</tr>
            <tr><th scope="row">Updated</th>{runs.map((r) => <td key={r.run_id}>{timestamp(r.updated_at)}</td>)}</tr>
          </tbody>
        </table>
        <p className="pair-link">
          <a href={`#compare/${runs[0].run_id}/${runs[1].run_id}`} target="_blank" rel="noopener noreferrer">
            Open pair in a new tab
          </a>
          This link needs the same local run history.
        </p>
      </details>
    </>
  );
}

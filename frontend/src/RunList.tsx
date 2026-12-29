import { targetPercent } from "./displayNumbers";
import { Icon } from "./Icon";
import { directionName } from "./savedInputs";
import type { RunSummary } from "./types";
import { isActive, type SavedLoad, type useRuns } from "./useRuns";

export function historyLoad(load: SavedLoad) {
  if (load.kind === "multiple") return `${load.count} loads`;
  const force = load.kind === "point" ? load.magnitude : load.total;
  const label = force.toLocaleString("en-US", { maximumSignificantDigits: 15 }).replace("-", "−");
  return `${load.kind === "point" ? "Point · " : ""}${label} N · ${directionName(load.direction)}`;
}

export function RunList({ jobs, selection, onSelect }: {
  jobs: ReturnType<typeof useRuns>;
  selection?: readonly (string | null)[];
  onSelect: (id: string) => void;
}) {
  const { runs, selectedId, loading, cursor } = jobs;
  return (
    <div className="run-list" aria-label="Newest runs first">
      <div className="list-heading" aria-hidden="true">
        <span>Status / Run ID</span><span>Saved setup</span><span>Steps</span><span>Updated</span>
      </div>
      {jobs.partialHistory && <div className="notice" role="alert">
        <p>Some history entries could not be read. You can still use the other runs.</p>
        <button type="button" className="secondary" onClick={() => void jobs.refresh()} disabled={!!loading}>
          Reload history
        </button>
      </div>}
      {runs.map((run) => {
        const setup = run.setup;
        const target = setup && (setup.example
          ? `${setup.example} · ${targetPercent(setup.target)}`
          : `${targetPercent(setup.target)} material`);
        const inputs = setup && `${setup.mesh} · ${historyLoad(setup.load)}`;
        const prompt = selection ? "Select to see inputs" : "Open for inputs";
        const description = setup ? `${target}. ${inputs}. Limit ${setup.limit}.` : prompt + ".";
        return (
          <button type="button" className="run-row" key={run.run_id}
            aria-label={`${selection ? "Select" : "Open"} run ${run.run_id}`}
            data-slot={selection?.[1] === run.run_id ? "B" : undefined}
            aria-pressed={selection ? selection.includes(run.run_id) : run.run_id === selectedId}
            disabled={selection && !selection.includes(null) && !selection.includes(run.run_id)}
            aria-description={`${runState(run, run.converged).label}. Iteration ${run.iteration}. Updated ${timestamp(run.updated_at)}. ${description}`}
            onClick={() => onSelect(run.run_id)}>
            <StatusBadge run={run} converged={run.converged} />
            <code title={run.run_id}>{shortId(run.run_id)}</code>
            <span className="history-model">{setup
              ? <><strong>{target}</strong><span>{inputs}</span></>
              : prompt}</span>
            <span className="iterations"><small>Steps </small>{run.iteration.toLocaleString()}
              {setup && ` / ${setup.limit.toLocaleString()}`}</span>
            <time dateTime={run.updated_at}>{timestamp(run.updated_at)}</time>
            {selection ? (
              <span className="pick-mark" aria-hidden="true">{selection[0] === run.run_id ? "A"
                : selection[1] === run.run_id ? "B" : <Icon name="plus" size={15} />}</span>
            ) : <Icon name="arrow" size={16} />}
          </button>
        );
      })}
      {cursor && <button type="button" className="more link-button" disabled={!!loading}
        onClick={() => void jobs.more()}>{loading === "more" ? "Loading…" : "Load more runs"}</button>}
    </div>
  );
}

const labels = { queued: "Queued", running: "Running", succeeded: "Completed", cancelled: "Cancelled", failed: "Failed" };
export function runState(run: RunSummary, converged?: boolean | null) {
  if (isActive(run) && run.cancel_requested) return { tone: "stopping", label: "Cancellation requested" };
  if (run.status === "succeeded" && typeof converged === "boolean") {
    return converged
      ? { tone: "converged", label: "Converged" }
      : { tone: "provisional", label: "Not converged" };
  }
  return { tone: run.status, label: labels[run.status] };
}

export function StatusBadge({ run, converged, detail }: {
  run: RunSummary; converged?: boolean | null; detail?: boolean;
}) {
  const { tone, label } = runState(run, converged);
  const inspected = run.status === "succeeded" && typeof converged === "boolean";
  return <span className={`status ${tone}`} role={detail ? "status" : undefined}
    title={!detail && tone === "succeeded" ? "Open this run to check convergence" : undefined}>
    {detail && inspected ? `Completed · ${label}` : label}
  </span>;
}

export function shortId(id: string) {
  return id.length > 12 ? `${id.slice(0, 8)}…${id.slice(-4)}` : id;
}

const dateFormatter = new Intl.DateTimeFormat("en", {
  month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit",
  hourCycle: "h23", timeZone: "UTC", timeZoneName: "short",
});

export function timestamp(value: string) {
  return dateFormatter.format(new Date(value));
}

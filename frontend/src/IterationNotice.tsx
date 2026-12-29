import { useRef, useState, type FormEvent } from "react";

import { targetPercent } from "./displayNumbers";
import { confirmMeshSize, MeshWarning } from "./MeshWarning";
import type { RunSnapshot, TopologyProblem } from "./types";

export function IterationNotice({ run, busy, onSubmitProblem }: {
  run: RunSnapshot;
  busy: boolean;
  onSubmitProblem: (problem: TopologyProblem) => Promise<RunSnapshot>;
}) {
  const { problem } = run;
  const { max_iterations: limit, volume_fraction: volume } = problem.optimization;
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);

  function open() {
    setError(null);
    input.current?.form?.reset();
    dialog.current?.showModal();
    input.current?.focus();
  }

  async function restart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const next = input.current!.valueAsNumber;
    if (!Number.isSafeInteger(next) || next <= limit) {
      setError(`Enter a whole number greater than ${limit}.`);
      input.current?.focus();
      return;
    }
    setError(null);
    if (!confirmMeshSize(event.currentTarget)) return;
    try {
      await onSubmitProblem({
        ...problem,
        optimization: { ...problem.optimization, max_iterations: next },
      });
      dialog.current?.close();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not submit the run.");
    }
  }

  if (run.iteration !== limit) {
    return (
      <div className="iteration-notice" role="status">
        <div><strong>Provisional result</strong><p>The run finished before meeting the tolerance.</p></div>
      </div>
    );
  }
  return (
    <>
      <div className="iteration-notice">
        <div role="status">
          <strong>Reached the {limit}-iteration limit</strong>
          <p>This layout may change with more iterations.</p>
        </div>
        <button type="button" className="secondary" onClick={open} disabled={busy} aria-haspopup="dialog">
          Increase limit
        </button>
      </div>
      <dialog ref={dialog} className="restart" aria-labelledby="restart-title" aria-describedby="restart-note"
        onCancel={(event) => { if (busy) event.preventDefault(); }}>
        <header className="panel-heading"><h2 id="restart-title">Run again with a higher limit</h2></header>
        <form onSubmit={restart} noValidate>
          <strong>Saved run · {targetPercent(volume, true)} material · {problem.mesh.element_counts.join(" × ")} cells</strong>
          <p id="restart-note">
            Enter a new total above {limit}. This starts over with the saved inputs and keeps your
            original result and current setup. More steps can take longer and may still end without convergence.
          </p>
          <MeshWarning counts={problem.mesh.element_counts} disabled={busy} />
          <label className="field">
            <span>New iteration limit</span>
            <input ref={input} type="number" inputMode="numeric" min={limit + 1} step="1" required
              disabled={busy} placeholder={`More than ${limit}`}
              aria-describedby={error ? "restart-error" : undefined}
              onChange={() => setError(null)} />
          </label>
          {error && <div id="restart-error" role="alert">{error}</div>}
          <div className="restart-actions">
            <button type="button" className="secondary" disabled={busy} onClick={() => dialog.current?.close()}>Cancel</button>
            <button className="primary" type="submit" disabled={busy}>{busy ? "Submitting…" : "Start new run"}</button>
          </div>
        </form>
      </dialog>
    </>
  );
}

import type { IterationResult, RunSnapshot } from "./types";

// Only the exact persisted interruption message identifies a lost running job.
export function wasInterrupted(run: RunSnapshot) {
  return run.status === "failed" && run.result === null &&
    run.error === "RunInterruptedError: process exited before run reached a terminal state";
}

function metricRow(step: IterationResult) {
  return Number.isSafeInteger(step?.iteration) && step.iteration > 0 &&
    Number.isFinite(step.compliance) && step.compliance >= 0 &&
    Number.isFinite(step.volume_fraction) && step.volume_fraction >= 0 && step.volume_fraction <= 1 &&
    Number.isFinite(step.density_change) && step.density_change >= 0;
}

// On a unit interval this absolute margin covers floating-point summation
// order in the saved and browser means, far below a displayed percentage.
// It applies only to reading a record and never changes a solver tolerance.
const meanRoundoff = 1e-12;

function meanDensity(values: number[]) {
  // Keep the display cross-check insensitive to the order of the reduction.
  let sum = 0;
  let correction = 0;
  for (const value of values) {
    const adjusted = value - correction;
    const next = sum + adjusted;
    correction = (next - sum) - adjusted;
    sum = next;
  }
  return sum / values.length;
}

export function successConflict(run: RunSnapshot) {
  if (run.status !== "succeeded") return;
  if (run.error !== null) return "The completion status conflicts with a saved solver error.";
  if (run.cancel_requested) return "The completion status conflicts with a cancellation request.";
}

// A single-run view can display an empty or partial curve. Its readable
// states must still agree with the final measurements and both fields.
export function readableResult(run: RunSnapshot) {
  const result = run.result;
  if (run.status !== "succeeded" || successConflict(run) || !result ||
      !Number.isFinite(result.compliance) || result.compliance < 0 ||
      !Array.isArray(result.history) || !result.history.every(metricRow)) return false;
  const [x, y, z] = run.problem.mesh.element_counts;
  const minimum = run.problem.optimization.minimum_density;
  const valid = (field: number[]) => Array.isArray(field) && field.length === x * y * z &&
    field.every((value) => Number.isFinite(value) && value >= minimum && value <= 1);
  const matches = (field: number[], step: number[]) => Array.isArray(step) && step.length === field.length &&
    field.every((value, i) => value === step[i]);
  if (!valid(result.physical_density) || !valid(result.design_density)) return false;
  const last = result.history.at(-1);
  return !last || (last.iteration === run.iteration && last.compliance === result.compliance &&
    matches(result.physical_density, last.physical_density) &&
    matches(result.design_density, last.design_density) &&
    Math.abs(meanDensity(result.physical_density) - last.volume_fraction) <= meanRoundoff);
}

// A comparison also needs the complete sequence and a saved verdict. Use
// the reported volume, never the target or a replacement computed here.
export function finalStep(run: RunSnapshot) {
  const result = run.result;
  if (run.status !== "succeeded" || !result || !readableResult(run) ||
      typeof result.converged !== "boolean" || result.history.length !== run.iteration ||
      run.iteration > run.problem.optimization.max_iterations) return;
  const size = result.physical_density.length;
  const complete = (field: number[]) => Array.isArray(field) && field.length === size;
  if (!result.history.every((step, i) => step.iteration === i + 1 &&
      complete(step.physical_density) && complete(step.design_density))) return;
  return result.history.at(-1);
}

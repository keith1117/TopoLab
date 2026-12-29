import { useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import { BeamExamples } from "./BeamExamples";
import type { BeamExample } from "./exampleProblems";
import { fromPercent, targetPercent, toPercent } from "./displayNumbers";
import { confirmMeshSize, MeshWarning } from "./MeshWarning";
import { Icon } from "./Icon";
import { defaults, formIssue, labels, problemFromValues, type Field, type Issue, type Values } from "./problemForm";
import type { RunSnapshot, TopologyProblem } from "./types";

const axes = ["x", "y", "z"];
const sides = ["min", "max"];

export function RunSubmissionForm({
  onSubmitProblem, onPreview, disabled, busy,
}: {
  onSubmitProblem: (problem: TopologyProblem) => Promise<RunSnapshot>;
  busy: boolean;
  onPreview: (problem: TopologyProblem | null) => void;
  disabled: boolean;
}) {
  const form = useRef<HTMLFormElement>(null);
  const revealField = useRef<Field | null>(null);
  const inputTop = useRef<number | null>(null);
  const [values, setValues] = useState(defaults);
  // Choose the initial expansion once, leaving later toggles to the user.
  const [expandGeometry] = useState(() =>
    !window.matchMedia?.("(max-width: 980px) and (max-height: 820px), (max-height: 699px)")?.matches);
  const [source, setSource] = useState<BeamExample | null>(null);
  const [editingPercent, setEditingPercent] = useState(false);
  const [issue, setIssue] = useState<Issue | null>(null);
  const [receipt, setReceipt] = useState<string | null>(null);

  function change(key: Field, value: string, percent = false) {
    if (key === "volumeFraction") setEditingPercent(percent);
    updateDraft({ ...values, [key]: value }, key);
  }

  function updateDraft(next: Values, edited?: Field) {
    // On a stacked layout the result above the form can shrink by an entire
    // chart when editing returns to the draft. Keep the inputs under the user.
    if (form.current && !revealField.current && window.matchMedia?.("(max-width: 980px)")?.matches) {
      inputTop.current = form.current.getBoundingClientRect().top;
    }
    setValues(next);
    setReceipt(null);
    try {
      const target = edited === "minimumDensity" || edited === "volumeFraction" ? edited : issue?.field;
      onPreview(problemFromValues(next, target));
      setIssue(null);
    } catch (error) {
      onPreview(null);
      // A new message on blur would move the submit button between pointer down and up.
      setIssue(formIssue(error));
    }
  }

  function loadInputs(example: BeamExample | null) {
    setSource(example);
    setEditingPercent(false);
    // Reapply the scroll adjustment even if the exact same preset was
    // active before switching from a taller saved result to the draft.
    updateDraft({ ...(example?.values ?? defaults) });
    form.current?.querySelector(".settings")?.scrollTo?.(0, 0);
  }

  function restoreDefaultMesh() {
    const { nx, ny, nz } = defaults;
    revealField.current = "nx";
    updateDraft({ ...values, nx, ny, nz });
  }

  function showIssue(error: unknown) {
    const problem = formIssue(error);
    revealField.current = problem.field ?? null;
    setIssue(problem);
  }

  useLayoutEffect(() => {
    const before = inputTop.current;
    inputTop.current = null;
    if (before === null || !form.current) return;
    const shift = form.current.getBoundingClientRect().top - before;
    if (shift) window.scrollBy(0, shift);
  }, [values]);

  // Wait for React to re-enable the inputs after a server-side rejection.
  useLayoutEffect(() => {
    const target = revealField.current;
    if (busy || !target) return;
    revealField.current = null;
    const name = editingPercent && target === "volumeFraction" ? "percent" : target;
    const field = form.current?.elements.namedItem(name);
    if (field instanceof HTMLElement) {
      const section = field.closest("details");
      if (section) section.open = true;
      field.focus({ preventScroll: true });
      field.scrollIntoView?.({ block: "center" });
    }
  }, [busy, issue, editingPercent, values]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || disabled) return;
    setIssue(null);
    setReceipt(null);
    let problem: TopologyProblem;
    try {
      problem = problemFromValues(values, issue?.field);
    } catch (error) {
      showIssue(error);
      return;
    }
    if (!confirmMeshSize(event.currentTarget)) return;
    try {
      const run = await onSubmitProblem(problem);
      setReceipt(run.run_id);
    } catch (error) {
      showIssue(error);
    }
  }

  function errorFor(...fields: Field[]) {
    if (!issue || (issue.field ? !fields.includes(issue.field) : fields.length > 0)) return null;
    return (
      <div className="form-error" id="setup-error" role="alert">
        <Icon name="alert" size={16} /><span>{issue.field === "volumeFraction" && editingPercent && !validVolume
          ? "Enter a material budget above 0% and up to 100%." : issue.message}</span>
      </div>
    );
  }

  function input(name: Field, options?: string[], compact = false) {
    const props = {
      name,
      value: values[name],
      required: true,
      disabled: busy,
      "aria-label": labels[name],
      "aria-invalid": issue?.field === name,
      "aria-describedby": issue?.field === name ? "setup-error" : undefined,
    };
    return (
      <label className={compact ? "axis-input" : "field"} key={name}>
        {compact
          ? <span aria-hidden="true">{name.slice(-1).toUpperCase()}</span>
          : <span>{labels[name]}</span>}
        {options ? (
          <select {...props} onChange={(e) => change(name, e.target.value)}>
            {options.map((item) => (
              <option key={item} value={item}>{options === axes ? item.toUpperCase() : item}</option>
            ))}
          </select>
        ) : (
          <input {...props} type="number" step="any" onChange={(e) => change(name, e.target.value)} />
        )}
      </label>
    );
  }

  const volume = Number(values.volumeFraction);
  const formatted = (value: string) => value === "" ? "—" :
    Number(value).toLocaleString("en-US", { maximumSignificantDigits: 6 }).replace("-", "−");
  const validVolume = volume > 0 && volume <= 1;
  const percent = toPercent(volume);
  const percentage = Math.min(100, Math.max(0, percent));
  return (
    <form className="card setup" id="setup" name="setup" ref={form}
      aria-label="Problem inputs" onSubmit={(e) => void submit(e)} noValidate>
      <header className="panel-heading">
        <h2><Icon name="setup" />Problem inputs</h2>
        <button type="button" className="link-button" disabled={busy} onClick={() => loadInputs(null)}
          title="Restore the default inputs">
          <Icon name="reset" size={15} />Reset
        </button>
      </header>
      <div className="settings">
        <BeamExamples current={values} source={source} busy={busy} onLoad={loadInputs} />
        <div className="budget">
          <div className="budget-inputs">
            {input("volumeFraction")}
            <span aria-hidden="true">=</span>
            <label className="percent-input">
              <input type="number" aria-label="Material budget (%)" name="percent" step="any" disabled={busy}
                aria-invalid={issue?.field === "volumeFraction"}
                aria-describedby={issue?.field === "volumeFraction" ? "setup-error" : undefined}
                value={values.volumeFraction === "" || !Number.isFinite(percent) ? "" : percent}
                onChange={(event) => change("volumeFraction", fromPercent(event.target.value), true)} />
              <span aria-hidden="true">%</span>
            </label>
          </div>
          {errorFor("volumeFraction")}
          <div className="range-row">
            <input
              aria-label="Target volume percentage" type="range" min="0" max="100" step="any"
              aria-valuetext={validVolume ? targetPercent(volume) : "Check material budget"}
              value={percentage} disabled={busy}
              style={{ backgroundSize: `${percentage}% 100%` }}
              onChange={(event) => change("volumeFraction", fromPercent(event.target.valueAsNumber.toFixed(1)), true)}
            />
          </div>
          <p>Set material use in either box.</p>
        </div>
        <Group title="Geometry & mesh" icon="grid" expanded={expandGeometry}
          description={`${values.nx} × ${values.ny} × ${values.nz} elements`}>
          <fieldset>
            <legend>Dimensions (m)</legend>
            <div className="field-grid triple">
              {input("lx", undefined, true)}{input("ly", undefined, true)}{input("lz", undefined, true)}
            </div>
            {errorFor("lx", "ly", "lz")}
          </fieldset>
          <fieldset>
            <legend>Elements per axis</legend>
            <div className="field-grid triple">
              {input("nx", undefined, true)}{input("ny", undefined, true)}{input("nz", undefined, true)}
            </div>
            {errorFor("nx", "ny", "nz")}
          </fieldset>
        </Group>
        <Group title="Supports & load" icon="load"
          description={`Fixed ${values.supportAxis.toUpperCase()} ${values.supportSide} · ${formatted(values.loadTotal)} N along ${values.loadDirection.toUpperCase()}`}>
          <div className="field-grid">
            {input("supportAxis", axes)}{input("supportSide", sides)}
            {errorFor("supportAxis", "supportSide")}
            {input("loadAxis", axes)}{input("loadSide", sides)}
            {errorFor("loadAxis", "loadSide")}
            {input("loadDirection", axes)}{input("loadTotal")}
            {errorFor("loadDirection", "loadTotal")}
          </div>
          <p>The fixed face cannot move. The signed force is shared across all nodes on the load face.</p>
        </Group>
        <Group title="Material" icon="layers"
          description={`${values.solidModulus ? Number((Number(values.solidModulus) / 1e9).toPrecision(5)) : "—"} GPa · Poisson ratio ${values.poissonRatio || "—"}`}>
          <div className="field-grid">
            {input("solidModulus")}{input("minimumModulus")}
            {errorFor("solidModulus", "minimumModulus")}
            {input("poissonRatio")}
            {errorFor("poissonRatio")}
          </div>
          <p>The model uses the same material properties in every direction. Higher solid modulus means a stiffer material.</p>
        </Group>
        <Group title="Solver settings" icon="settings"
          description={`${values.maxIterations || "—"} iterations max · ${values.convergenceTolerance || "—"} tolerance`}>
          <div className="field-grid">
            {input("filterRadius")}{input("penalty")}
            {errorFor("filterRadius", "penalty")}
            {input("minimumDensity")}{input("moveLimit")}
            {errorFor("minimumDensity", "moveLimit")}
            {input("convergenceTolerance")}{input("maxIterations")}
            {errorFor("convergenceTolerance", "maxIterations")}
          </div>
          <p>Each iteration adjusts the layout. A smaller tolerance asks for less change between steps. The iteration limit caps the number of steps.</p>
        </Group>
      </div>
      <div className="submit-area">
        <MeshWarning counts={[+values.nx, +values.ny, +values.nz]} disabled={busy} onReduce={restoreDefaultMesh} />
        {errorFor()}
        <span role="status" className="sr-only">{receipt && `Run ${receipt} submitted.`}</span>
        <button className="primary" type="submit" disabled={disabled || busy}>
          <Icon name="play" size={17} />
          {busy ? "Submitting…" : disabled ? "Loading history…" : "Submit optimization"}
        </button>
      </div>
    </form>
  );
}

function Group({ title, icon, children, expanded, description }: {
  description: string;
  title: string;
  icon: "layers" | "load" | "settings" | "grid";
  children: ReactNode;
  expanded?: boolean;
}) {
  return (
    <details open={expanded}>
      <summary>
        <Icon name={icon} />
        <span>{title}<small>{description}</small></span>
        <Icon name="chevron" size={16} />
      </summary>
      <div className="group-content">{children}</div>
    </details>
  );
}

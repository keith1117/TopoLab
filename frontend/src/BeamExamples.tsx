import { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { targetPercent, toPercent } from "./displayNumbers";
import { examples, reference, type BeamExample } from "./exampleProblems";
import { Icon } from "./Icon";
import { defaults, labels, type Field, type Values } from "./problemForm";

const fields = Object.keys(defaults) as Field[];

function changes(current: Values, next: Values) {
  return fields.filter((key) => {
    const a = current[key];
    const b = next[key];
    return a !== b && (!a.trim() || Number(a) !== Number(b));
  });
}

function display(key: Field, raw: string) {
  if (!raw.trim()) return "Empty";
  const value = Number(raw);
  if (!Number.isFinite(value)) return raw.toUpperCase();
  if (key === "volumeFraction") return Number.isFinite(toPercent(value)) ? targetPercent(value) : "Out of range";
  const digits = Number.isSafeInteger(value) ? value.toLocaleString("en-US") : String(value);
  return digits.replace("-", "−");
}

// A schematic of the uncut domain. The same geometry is used for both budgets.
function BeamSketch({ sideways }: { sideways: boolean }) {
  const arrow = sideways ? "M115 53 151 35m-4 10 4-10-11-2" : "M128 5v29m-7-8 7 8 7-8";
  return (
    <svg className="beam-sketch" viewBox="0 0 160 80" aria-hidden="true" fill="none">
      <g strokeLinejoin="round" stroke="#5689d7" strokeWidth="1.2">
        <path d="M12 23 36 11 140 30 116 42Z" fill="#eaf3ff" />
        <path d="M12 23 116 42V69L12 50Z" fill="#c2dcfa" />
        <path d="M116 42 140 30V57L116 69Z" fill="#95beee" />
        <g strokeWidth="0.68" opacity=".8">
          {Array.from({ length: 7 }, (_, i) => (
            <path key={i} d="M12 50V23l24-12" transform={`translate(${13 * (i + 1)} ${19 * (i + 1) / 8})`} />
          ))}
          <path d="M12 29.75l104 19 24-12M12 36.5l104 19 24-12M12 43.25l104 19 24-12" />
          <path d="M20 19l104 19v27M28 15l104 19v27" />
        </g>
        <path d="M12 23 36 11V38L12 50Z" fill="#518efe" fillOpacity=".35" stroke="#245ed5" strokeWidth="1.7" />
        <path d="M12 32 23 17.5M12 41 34 12M12 50 36 19M23 44.5 36 28" stroke="#245ed5" />
      </g>
      <path d={arrow}
        stroke="white" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
      <path d={arrow}
        stroke="#ec590e" strokeWidth="3.3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function BeamExamples({ current, source, busy, onLoad }: {
  current: Values;
  source: BeamExample | null;
  busy: boolean;
  onLoad: (example: BeamExample) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [choice, setChoice] = useState<BeamExample | null>(null);
  const changed = choice ? changes(current, choice.values) : [];
  const edited = source && changes(current, source.values).length > 0;
  const caption = !source ? `${examples.length} editable setups` : edited ? `Edited from ${source.name}`
    : `${source.name} · ${reference.maxIterations} steps max`;

  useLayoutEffect(() => {
    const element = dialog.current;
    if (choice && element && !element.open) {
      element.showModal();
      element.querySelector<HTMLInputElement>("input:checked")?.focus();
    }
  }, [choice]);

  function dismiss() {
    dialog.current?.close();
    setChoice(null);
  }

  function load() {
    if (busy || !choice) return;
    dismiss();
    onLoad(choice);
  }

  return (
    <>
      <button type="button" className="example-trigger" disabled={busy} aria-haspopup="dialog" onClick={() => setChoice(source ?? examples[0])}>
        <BeamSketch sideways={source?.values.loadDirection === "z"} />
        <span><strong>Beam examples</strong><small>{caption}</small></span>
        <Icon name="arrow" size={17} />
      </button>
      {/* Keep the radio group outside the run form. Enter must never submit a problem here. */}
      {createPortal(
        <dialog ref={dialog} className="beam-examples" aria-labelledby="examples-heading" aria-describedby="examples-intro"
          onCancel={() => setChoice(null)}>
          {choice && <>
            <header className="panel-heading">
              <h2 id="examples-heading"><Icon name="layers" />Beam examples</h2>
              <button type="button" aria-label="Close examples" onClick={dismiss}>
                <Icon name="close" />
              </button>
            </header>
            <div className="examples-body">
              <p id="examples-intro">Load a draft, then edit or submit it.</p>
              <fieldset className="example-choices">
                <legend className="sr-only">Choose a beam</legend>
                {examples.map((example, index) => {
                  const { name, values } = example;
                  const side = values.loadDirection === "z";
                  const percent = targetPercent(Number(values.volumeFraction));
                  return (
                    <label key={name} className={choice === example ? "selected" : ""}>
                      <input type="radio" name="beam-example" checked={choice === example}
                        aria-label={name} aria-describedby={`beam-data-${index}`} onChange={() => setChoice(example)} />
                      <strong>{name}</strong>
                      <BeamSketch sideways={side} />
                      <span className="beam-data" id={`beam-data-${index}`}>
                        <span>{percent} material</span>
                        <span className="beam-budget" aria-hidden="true"><span style={{ width: percent }} /></span>
                        <span>{side ? "Sideways" : "Downward"}<span className="beam-axis"> ({side ? "−Z" : "−Y"})</span></span>
                      </span>
                    </label>
                  );
                })}
              </fieldset>
              <div className="example-summary">
                {reference.nx} × {reference.ny} × {reference.nz} cells · {Math.abs(Number(reference.loadTotal)).toLocaleString("en-US")} N · {reference.maxIterations} steps max
              </div>
              <div className="example-diff" aria-live="polite" aria-atomic="true">
                <p>{choice.note}</p>
                {changed.length ? (
                  <>
                    <h3>Changes to your inputs ({changed.length})</h3>
                    <ul aria-label="Input changes">
                      {changed.map((key) => {
                        const before = display(key, current[key]);
                        const after = display(key, choice.values[key]);
                        const long = Math.max(before.length, after.length) > 7;
                        return (
                          <li key={key} className={long ? "long-change" : ""}>
                            <span>{labels[key]}{["lx", "ly", "lz"].includes(key) && " (m)"}</span>
                            <span>{before}</span>
                            <Icon name="arrow" size={14} />
                            <strong><span className="sr-only">to </span>{after}</strong>
                          </li>
                        );
                      })}
                    </ul>
                  </>
                ) : <p className="example-same">Your inputs already match this example.</p>}
              </div>
            </div>
            <footer>
              <button type="button" className="secondary" onClick={dismiss}>Cancel</button>
              <button type="button" className="primary" onClick={load} disabled={busy}>Load example</button>
            </footer>
          </>}
        </dialog>,
        document.body,
      )}
    </>
  );
}

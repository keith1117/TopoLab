import { useId } from "react";

import { defaults } from "./problemForm";

// Largest mesh in the existing public local benchmark (docs/getting_started.md).
// A prompt threshold, not a prediction of a machine's usable memory.
const REVIEW_ABOVE = 45 * 18 * 9;

// src/topolab/fem.py assembles two int64 indices and one float64 value per entry.
const ASSEMBLY_BYTES_PER_ELEMENT = 24 * 24 * 3 * 8;

export function confirmMeshSize(form: HTMLFormElement) {
  const box = form.elements.namedItem("reviewMesh");
  if (!(box instanceof HTMLInputElement) || box.checked) return true;
  box.focus({ preventScroll: true });
  box.closest(".mesh-warning")?.scrollIntoView?.({ block: "nearest" });
  return false;
}

export function MeshWarning({ counts, disabled, onReduce }: {
  counts: number[];
  disabled: boolean;
  onReduce?: () => void;
}) {
  const id = useId();
  if (!counts.every((n) => Number.isSafeInteger(n) && n > 0)) return null;
  const cells = counts.reduce((total, n) => total * n, 1);
  if (cells <= REVIEW_ABOVE) return null;
  const bytes = cells * ASSEMBLY_BYTES_PER_ELEMENT;
  const estimate = bytes >= 2 ** 30
    ? `${(bytes / 2 ** 30).toFixed(2)} GiB`
    : `${(bytes / 2 ** 20).toFixed(1)} MiB`;

  return (
    <div className="mesh-warning">
      <div role="status" id={id}>
        <strong>Large mesh · {cells.toLocaleString("en-US")} elements</strong>
        <p>Three assembly arrays alone need about {estimate}. The full solve may take
          much longer or run out of memory. Check the box to proceed.</p>
      </div>
      <div className="mesh-actions">
        <label>
          <input key={counts.join("/")} type="checkbox" name="reviewMesh"
            required disabled={disabled} aria-describedby={id} />
          Use this large mesh
        </label>
        {onReduce && <button type="button" disabled={disabled} onClick={onReduce}>
          Use {defaults.nx} × {defaults.ny} × {defaults.nz}
        </button>}
      </div>
    </div>
  );
}

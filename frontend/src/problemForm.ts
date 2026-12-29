import { targetPercent } from "./displayNumbers";
import type { Axis, FaceSide, TopologyProblem } from "./types";

export const defaults = {
  nx: "8", ny: "4", nz: "3",
  lx: "1", ly: "0.4", lz: "0.3",
  solidModulus: "200000000000", minimumModulus: "200000", poissonRatio: "0.3",
  supportAxis: "x", supportSide: "min", loadAxis: "x", loadSide: "max",
  loadDirection: "y", loadTotal: "-1000",
  volumeFraction: "0.3", filterRadius: "0.15", penalty: "3",
  minimumDensity: "0.001", moveLimit: "0.2", convergenceTolerance: "0.01",
  maxIterations: "40",
};
export type Field = keyof typeof defaults;
export type Values = Record<Field, string>;

export const labels: Record<Field, string> = {
  nx: "Elements X", ny: "Elements Y", nz: "Elements Z",
  lx: "Length X", ly: "Length Y", lz: "Length Z",
  solidModulus: "Solid modulus (Pa)", minimumModulus: "Minimum modulus (Pa)",
  poissonRatio: "Poisson ratio", supportAxis: "Fixed axis", supportSide: "Fixed side",
  loadAxis: "Load face axis", loadSide: "Load face side", loadDirection: "Load direction",
  loadTotal: "Total load (N)", volumeFraction: "Volume fraction",
  filterRadius: "Filter radius (m)", penalty: "Penalty", minimumDensity: "Minimum density",
  moveLimit: "Move limit", convergenceTolerance: "Convergence tolerance",
  maxIterations: "Maximum iterations",
};

export type Issue = { message: string; field?: Field };

class FieldError extends Error {
  constructor(readonly field: Field, message: string) {
    super(message);
  }
}

const apiFields: Record<string, Field> = {
  "mesh.element_counts.0": "nx", "mesh.element_counts.1": "ny", "mesh.element_counts.2": "nz",
  "mesh.lengths.0": "lx", "mesh.lengths.1": "ly", "mesh.lengths.2": "lz",
  "material.solid_modulus": "solidModulus", "material.minimum_modulus": "minimumModulus",
  "material.poisson_ratio": "poissonRatio", "loads.0.total": "loadTotal",
  "loads.0.axis": "loadAxis", "loads.0.side": "loadSide", "loads.0.direction": "loadDirection",
  "supports.0.axis": "supportAxis", "supports.0.side": "supportSide",
  "optimization.volume_fraction": "volumeFraction", "optimization.filter_radius": "filterRadius",
  "optimization.penalty": "penalty", "optimization.minimum_density": "minimumDensity",
  "optimization.move_limit": "moveLimit", "optimization.convergence_tolerance": "convergenceTolerance",
  "optimization.max_iterations": "maxIterations",
};

export function formIssue(error: unknown): Issue {
  if (error instanceof FieldError) return { message: error.message, field: error.field };
  const message = error instanceof Error ? error.message : "Unexpected request failure";
  const path = error instanceof Error && "location" in error && Array.isArray(error.location)
    ? error.location.filter((item) => item !== "body" && item !== "face").join(".")
    : "";
  return { message, field: Object.hasOwn(apiFields, path) ? apiFields[path] : undefined };
}

export function problemFromValues(values: Values, edited?: Field): TopologyProblem {
  const read = (key: Field) => {
    const value = Number(values[key]);
    if (!values[key].trim() || !Number.isFinite(value)) {
      throw new FieldError(key, `Enter a number for ${labels[key]}.`);
    }
    return value;
  };
  const positive = (key: Field) => {
    const value = read(key);
    if (value <= 0) throw new FieldError(key, `${labels[key]} must be greater than zero.`);
    return value;
  };
  const integer = (key: Field) => {
    const value = positive(key);
    if (!Number.isSafeInteger(value)) {
      throw new FieldError(key, `${labels[key]} must be a whole number within the safe integer range.`);
    }
    return value;
  };
  const ratio = (key: Field) => {
    const value = positive(key);
    if (value > 1) throw new FieldError(key, `${labels[key]} must be 1 or less.`);
    return value;
  };
  const axis = (key: Field): Axis => {
    const value = values[key];
    if (value === "x" || value === "y" || value === "z") return value;
    throw new FieldError(key, "Select an axis.");
  };
  const side = (key: Field): FaceSide => {
    const value = values[key];
    if (value === "min" || value === "max") return value;
    throw new FieldError(key, "Select a face.");
  };
  const volume = ratio("volumeFraction");
  const mesh = {
    element_counts: [integer("nx"), integer("ny"), integer("nz")],
    lengths: [positive("lx"), positive("ly"), positive("lz")],
  } satisfies TopologyProblem["mesh"];
  if (values.supportAxis === values.loadAxis && values.supportSide === values.loadSide) {
    const face = axis("loadAxis").toUpperCase();
    const opposite = side("loadSide") === "min" ? "max" : "min";
    throw new FieldError("loadSide",
      `${face} ${values.loadSide} is fixed and cannot move. Apply the load to a different face, such as ${face} ${opposite}.`);
  }
  const load = read("loadTotal");
  if (load === 0) throw new FieldError("loadTotal", "Total load must be nonzero.");
  const solid = positive("solidModulus");
  const minimum = positive("minimumModulus");
  if (minimum >= solid) {
    throw new FieldError("minimumModulus", "Minimum modulus must be less than solid modulus.");
  }
  const poisson = read("poissonRatio");
  if (poisson <= -1 || poisson >= 0.5) {
    throw new FieldError("poissonRatio", "Poisson ratio must be greater than −1 and less than 0.5.");
  }
  const penalty = read("penalty");
  if (penalty < 1) throw new FieldError("penalty", "Penalty must be at least 1.");
  const minimumDensity = positive("minimumDensity");
  if (minimumDensity >= volume) {
    if (edited === "volumeFraction" && minimumDensity < 1) {
      throw new FieldError("volumeFraction",
        `Keep more material. The budget must be greater than ${targetPercent(minimumDensity)}, the current minimum density.`);
    }
    throw new FieldError("minimumDensity", "Minimum density must be less than volume fraction.");
  }
  return {
    mesh,
    material: { solid_modulus: solid, minimum_modulus: minimum, poisson_ratio: poisson },
    supports: [{ axis: axis("supportAxis"), side: side("supportSide"), directions: ["x", "y", "z"] }],
    loads: [{
      kind: "face", axis: axis("loadAxis"), side: side("loadSide"),
      direction: axis("loadDirection"), total: load,
    }],
    optimization: {
      volume_fraction: volume,
      filter_radius: positive("filterRadius"),
      penalty,
      minimum_density: minimumDensity,
      move_limit: ratio("moveLimit"),
      convergence_tolerance: positive("convergenceTolerance"),
      max_iterations: integer("maxIterations"),
    },
    initial_density: null,
  };
}

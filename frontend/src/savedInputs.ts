import { targetPercent } from "./displayNumbers";
import type { Direction, TopologyProblem } from "./types";

export function directionName(direction: Direction) {
  return typeof direction === "number" ? "XYZ"[direction] : direction.toUpperCase();
}

export function loadDescription(loads: TopologyProblem["loads"]) {
  return loads.map((load) => {
    const force = load.kind === "face" ? load.total : load.magnitude;
    const value = (Number.isSafeInteger(force) ? force.toLocaleString("en-US") : String(force)).replace("-", "−");
    const location = load.kind === "face" ? `on ${load.axis.toUpperCase()} ${load.side}` : `at node ${load.node}`;
    return `${value} N along ${directionName(load.direction)} ${location}`;
  }).join(" · ");
}

// The server owns numerical validation. At the display boundary, missing
// saved inputs must never be treated as two matching values.
export function hasSavedInputs(problem: TopologyProblem) {
  const grid = problem?.mesh?.element_counts;
  const lengths = problem?.mesh?.lengths;
  const settings = problem?.optimization;
  const material = problem?.material;
  if (!settings || !material || !Array.isArray(grid) || grid.length !== 3 ||
      !grid.every((n) => Number.isSafeInteger(n) && n > 0) ||
      !Array.isArray(lengths) || lengths.length !== 3 || !lengths.every((v) => Number.isFinite(v) && v > 0)) {
    return false;
  }
  const values = [
    settings.max_iterations, settings.volume_fraction, settings.penalty, settings.filter_radius,
    settings.minimum_density, settings.move_limit, settings.convergence_tolerance,
    material.solid_modulus, material.minimum_modulus, material.poisson_ratio,
  ];
  if (!values.every(Number.isFinite) ||
      !(settings.minimum_density > 0 && settings.minimum_density < settings.volume_fraction && settings.volume_fraction <= 1) ||
      !Number.isSafeInteger(settings.max_iterations) || settings.max_iterations < 1 ||
      settings.penalty < 1 || settings.filter_radius <= 0 || settings.convergence_tolerance <= 0 ||
      settings.move_limit <= 0 || settings.move_limit > 1 ||
      material.minimum_modulus <= 0 || material.minimum_modulus >= material.solid_modulus ||
      material.poisson_ratio <= -1 || material.poisson_ratio >= 0.5) return false;
  const nodes = (grid[0] + 1) * (grid[1] + 1) * (grid[2] + 1);
  const start = problem.initial_density;
  const direction = (value: Direction) => ["x", "y", "z", 0, 1, 2].includes(value);
  const face = (value: { axis: string; side: string }) =>
    ["x", "y", "z"].includes(value.axis) && ["min", "max"].includes(value.side);
  return (start === null || (Array.isArray(start) && start.length === grid[0] * grid[1] * grid[2] &&
      start.every((value) => Number.isFinite(value) && value >= settings.minimum_density && value <= 1))) &&
    Array.isArray(problem.supports) && problem.supports.length > 0 &&
    problem.supports.every((s) => s && face(s) && Array.isArray(s.directions) && s.directions.length && s.directions.every(direction)) &&
    Array.isArray(problem.loads) && problem.loads.length > 0 && problem.loads.every((load) =>
      load && direction(load.direction) && (load.kind === "face" ? face(load) && Number.isFinite(load.total) && load.total !== 0
        : load.kind === "point" && Number.isSafeInteger(load.node) && load.node >= 0 && load.node < nodes &&
          Number.isFinite(load.magnitude) && load.magnitude !== 0));
}

const labels = {
  dimensions: "Dimensions (m)",
  mesh: "Mesh",
  target: "Material target",
  limit: "Iteration limit",
  support: "Support",
  load: "Load",
  start: "Starting density",
  solid: "Solid modulus (Pa)",
  minimum: "Minimum modulus (Pa)",
  poisson: "Poisson ratio",
  radius: "Filter radius (m)",
  penalty: "Penalty",
  lowerBound: "Minimum density",
  move: "Move limit",
  tolerance: "Convergence tolerance",
};

type Field = keyof typeof labels;
const fields = Object.keys(labels) as Field[];

function inputValues({ mesh, optimization, loads, supports, material, initial_density }: TopologyProblem) {
  return {
    dimensions: mesh.lengths.join(" × "),
    mesh: mesh.element_counts.join(" × ") + " elements",
    target: targetPercent(optimization.volume_fraction),
    limit: String(optimization.max_iterations),
    support: supports.map((face) =>
      `${face.axis.toUpperCase()} ${face.side} (${face.directions.map(directionName).join(", ")})`
    ).join(" · "),
    load: loadDescription(loads),
    start: initial_density === null ? "Uniform" : "Supplied values",
    solid: String(material.solid_modulus),
    minimum: String(material.minimum_modulus),
    poisson: String(material.poisson_ratio),
    radius: String(optimization.filter_radius),
    penalty: String(optimization.penalty),
    lowerBound: String(optimization.minimum_density),
    move: String(optimization.move_limit),
    tolerance: String(optimization.convergence_tolerance),
  };
}

export function savedInputs(problem: TopologyProblem) {
  const values = inputValues(problem);
  return fields.map((id) => ({
    id,
    label: id === "target" ? "Volume target" : labels[id],
    value: id === "target" ? targetPercent(problem.optimization.volume_fraction, true) : values[id],
  }));
}

export function inputChanges(a: TopologyProblem, b: TopologyProblem) {
  const left = inputValues(a);
  const right = inputValues(b);
  const first = a.initial_density;
  const second = b.initial_density;
  if (first && second) {
    const index = first.findIndex((value, i) => value !== second[i]);
    if (first.length !== second.length) {
      left.start = `${first.length} supplied values`;
      right.start = `${second.length} supplied values`;
    } else if (index >= 0) {
      // Identify the first differing cell without rendering a full density array.
      left.start = `Cell ${index + 1} = ${first[index]}`;
      right.start = `Cell ${index + 1} = ${second[index]}`;
    }
  }
  const targetA = a.optimization.volume_fraction;
  const targetB = b.optimization.volume_fraction;
  const exact = targetA !== targetB && left.target === right.target;
  if (exact) {
    left.target = String(targetA);
    right.target = String(targetB);
  }
  return fields.filter((id) => left[id] !== right[id]).map((id) => ({
    id,
    label: id === "target" && exact ? "Material target (fraction)" : labels[id],
    left: left[id],
    right: right[id],
  }));
}

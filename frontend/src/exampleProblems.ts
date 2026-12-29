import { defaults, problemFromValues } from "./problemForm";
import type { TopologyProblem } from "./types";

// A common cap lets the 40% example finish without changing the ordinary form.
export const reference = { ...defaults, maxIterations: "80" };
export const examples = [
  {
    name: "Reference beam", values: reference,
    note: "Start at 30% material with a downward force on the free end.",
  },
  {
    name: "More material", values: { ...reference, volumeFraction: "0.4" },
    note: "Keep the reference load and raise the budget from 30% to 40%.",
  },
  {
    name: "Side load", values: { ...reference, loadDirection: "z" },
    note: "Keep the 30% reference budget and turn the load sideways.",
  },
];

export type BeamExample = typeof examples[number];

const problems = examples.map(({ name, values }) => ({ name, problem: problemFromValues(values) }));

// A match describes the saved input, not how the user created it. Compare
// JSON values exactly, including array order, independent of object key order.
function sameInput(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (!a || !b || typeof a !== "object" || typeof b !== "object") return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const fields = Object.entries(a);
  return fields.length === Object.keys(b).length &&
    fields.every(([key, value]) => Object.hasOwn(b, key) && sameInput(value, Reflect.get(b, key)));
}

export function matchingExample(problem: TopologyProblem) {
  if (problem.initial_density !== null) return;
  return problems.find((item) => sameInput(item.problem, problem))?.name;
}

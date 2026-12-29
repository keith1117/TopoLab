import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { examples, matchingExample } from "./exampleProblems";
import { defaults, problemFromValues } from "./problemForm";
import { RunSubmissionForm } from "./RunSubmissionForm";
import type { RunSnapshot, TopologyProblem } from "./types";

function form(busy = false) {
  const onPreview = vi.fn();
  const onSubmitProblem = vi.fn(async (problem: TopologyProblem) =>
    ({ run_id: "example-run", problem }) as RunSnapshot);
  render(<RunSubmissionForm {...{ busy, onPreview, onSubmitProblem }} disabled={false} />);
  return { onPreview, onSubmitProblem };
}

function browse() {
  fireEvent.click(screen.getByRole("button", { name: /Beam examples/ }));
  return within(screen.getByRole("dialog", { name: "Beam examples" }));
}

function edit(name: string, value: string) {
  fireEvent.change(screen.getByLabelText(name), { target: { value } });
}

async function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
  await screen.findByText("Run example-run submitted.");
}

describe("Editable beam examples", () => {
  it.each([
    ["Reference beam", 0.3, "y"],
    ["More material", 0.4, "y"],
    ["Side load", 0.3, "z"],
  ] as const)("previews %s and submits only the final draft", async (name, budget, direction) => {
    const { onPreview, onSubmitProblem } = form();
    const chooser = browse();
    expect(chooser.getAllByRole("radio")).toHaveLength(3);
    fireEvent.click(chooser.getByRole("radio", { name: new RegExp(name) }));
    const selected = chooser.getByRole("radio", { name });
    expect(selected).toBeChecked();
    expect(selected).toHaveAccessibleDescription(
      new RegExp(`${budget * 100}% material.*${direction === "z" ? "Sideways.*−Z" : "Downward.*−Y"}`),
    );
    const changes = chooser.getByRole("list", { name: "Input changes" });
    expect(changes).toHaveTextContent(/Maximum iterations.*40.*80/);
    if (budget === 0.4) expect(changes).toHaveTextContent(/Volume fraction.*30%.*40%/);
    if (direction === "z") expect(changes).toHaveTextContent(/Load direction.*Y.*Z/);
    expect(screen.getByLabelText("Maximum iterations")).toHaveValue(40);
    expect(onPreview).not.toHaveBeenCalled();
    fireEvent.click(chooser.getByRole("button", { name: "Load example" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(onSubmitProblem).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Material budget (%)")).toHaveValue(100 * budget);
    expect(screen.getByLabelText("Load direction")).toHaveValue(direction);
    expect(screen.getByLabelText("Maximum iterations")).toHaveValue(80);
    await submit();
    expect(onSubmitProblem).toHaveBeenCalledOnce();
    const submitted = onSubmitProblem.mock.calls[0][0];
    expect(submitted).toStrictEqual({
      mesh: { element_counts: [8, 4, 3], lengths: [1, 0.4, 0.3] },
      material: { solid_modulus: 200000000000, minimum_modulus: 200000, poisson_ratio: 0.3 },
      supports: [{ axis: "x", side: "min", directions: ["x", "y", "z"] }],
      loads: [{ kind: "face", axis: "x", side: "max", total: -1000, direction }],
      optimization: {
        volume_fraction: budget, filter_radius: 0.15, minimum_density: 0.001,
        convergence_tolerance: 0.01, move_limit: 0.2, penalty: 3, max_iterations: 80,
      },
      initial_density: null,
    });
    expect(onPreview).toHaveBeenCalledExactlyOnceWith(submitted);
  });

  it("lists all edits before replacing them and lets the user cancel without changing an invalid draft", () => {
    const { onSubmitProblem, onPreview } = form();
    edit("Length X", "2");
    edit("Material budget (%)", "30.5");
    fireEvent.click(screen.getByText("Supports & load"));
    edit("Total load (N)", "");
    edit("Solid modulus (Pa)", "10");
    edit("Penalty", "2.25");
    edit("Elements Y", "1000");
    const before = onPreview.mock.calls.length;
    const chooser = browse();
    const changes = chooser.getByRole("list", { name: "Input changes" });
    expect(within(changes).getAllByRole("listitem")).toHaveLength(7);
    expect(changes).toHaveTextContent(/Length X.*2.*1/);
    expect(changes).toHaveTextContent(/Total load \(N\).*Empty.*−1,000/);
    expect(changes).toHaveTextContent(/Volume fraction.*30.5%.*30%/);
    fireEvent.click(chooser.getByRole("radio", { name: /More material/ }));
    fireEvent.click(chooser.getByRole("button", { name: "Cancel" }));
    expect(onPreview).toHaveBeenCalledTimes(before);
    expect(screen.getByLabelText("Total load (N)")).toHaveValue(null);
    expect(screen.getByLabelText("Length X")).toHaveValue(2);
    expect(screen.getByRole("alert")).toBeVisible();
    const reopened = browse();
    expect(reopened.getByRole("radio", { name: /Reference beam/ })).toBeChecked();
    fireEvent.click(reopened.getByRole("button", { name: "Load example" }));
    expect(screen.getByLabelText("Length X")).toHaveValue(1);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("checkbox", { name: /large mesh/ })).toBeNull();
    expect(onSubmitProblem).not.toHaveBeenCalled();
  });

  it("replaces the entire example, allows further edits and restores ordinary defaults on reset", async () => {
    const { onSubmitProblem } = form();
    for (const name of ["More material", "Side load"]) {
      const chooser = browse();
      fireEvent.click(chooser.getByRole("radio", { name }));
      fireEvent.click(chooser.getByRole("button", { name: "Load example" }));
    }
    expect(screen.getByLabelText("Material budget (%)")).toHaveValue(30);
    expect(screen.getByLabelText("Load direction")).toHaveValue("z");
    edit("Volume fraction", "0.300");
    const same = browse();
    expect(same.getByRole("radio", { name: "Side load" })).toBeChecked();
    expect(same.getByText(/already match/)).toBeVisible();
    fireEvent.click(same.getByRole("button", { name: "Cancel" }));
    edit("Material budget (%)", "36.5");
    edit("Total load (N)", "-870");
    expect(screen.getByText(/Edited from Side load/)).toBeVisible();
    await submit();
    const problem = onSubmitProblem.mock.calls[0][0];
    expect(problem.loads[0]).toMatchObject({ direction: "z", total: -870 });
    expect(problem.optimization.volume_fraction).toBe(0.365);
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.getByLabelText("Maximum iterations")).toHaveValue(40);
    expect(screen.getByLabelText("Material budget (%)")).toHaveValue(30);
    expect(screen.getByLabelText("Load direction")).toHaveValue("y");
    expect(screen.queryByText(/Edited from/)).toBeNull();
    expect(onSubmitProblem).toHaveBeenCalledOnce();
  });

  it("keeps a stacked form in view when the same example is loaded twice", () => {
    const { onSubmitProblem } = form();
    const load = () => fireEvent.click(browse().getByRole("button", { name: "Load example" }));
    load();
    const formElement = screen.getByRole("form", { name: "Problem inputs" });
    const position = vi.spyOn(formElement, "getBoundingClientRect")
      .mockReturnValueOnce(new DOMRect(0, 52, 320, 490))
      .mockReturnValueOnce(new DOMRect(0, -152, 320, 490));
    const scroll = vi.fn();
    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    vi.stubGlobal("scrollBy", scroll);
    try {
      load();
      expect(scroll).toHaveBeenCalledWith(0, -204);
      expect(onSubmitProblem).not.toHaveBeenCalled();
    } finally {
      vi.unstubAllGlobals();
      position.mockRestore();
    }
  });

  it("disables example selection during submission", () => {
    form(true);
    expect(screen.getByRole("button", { name: /Beam examples/ })).toBeDisabled();
  });
});

describe("Saved example labels", () => {
  it("recognizes the exact problems independent of JSON key order", () => {
    for (const { name, values } of examples) {
      const { mesh, ...problem } = problemFromValues(values);
      expect(matchingExample({ ...problem, mesh })).toBe(name);
    }
  });

  it("does not label similar inputs, point loads or supplied densities", () => {
    const reference = problemFromValues(examples[0].values);
    expect(matchingExample(problemFromValues(defaults))).toBeUndefined();
    for (const change of [
      { nx: "9" }, { lz: "0.31" }, { poissonRatio: "0.31" }, { supportAxis: "y" },
      { convergenceTolerance: "0.0100001" }, { loadTotal: "1000" }, { volumeFraction: "0.30001" },
    ]) {
      expect(matchingExample(problemFromValues({ ...examples[0].values, ...change }))).toBeUndefined();
    }
    expect(matchingExample({ ...reference, loads: [
      { kind: "point", magnitude: -1000, direction: "y", node: 8 },
    ] })).toBeUndefined();
    expect(matchingExample({ ...reference, loads: [...reference.loads, ...reference.loads] })).toBeUndefined();
    expect(matchingExample({ ...reference, initial_density: Array(96).fill(0.3) })).toBeUndefined();
  });
});

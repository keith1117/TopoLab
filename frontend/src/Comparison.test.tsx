import { act, createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import type { RunSnapshot } from "./types";

vi.mock("plotly.js-gl3d-dist-min", () => ({
  default: { react: async () => ({ layout: {}, on: vi.fn() }), relayout: vi.fn(async () => {}), purge: vi.fn() },
}));

vi.mock("plotly.js-basic-dist-min", () => ({
  default: { react: async () => ({ layout: {} }), purge: vi.fn() },
}));

function saved(id: string, target = 0.3, compliance = 10, density = target === 0.4 ? [0.34, 0.44] : [0.12, 0.46]): RunSnapshot {
  return {
    run_id: id, status: "succeeded", iteration: 1, cancel_requested: false, error: null,
    created_at: "2026-11-20T01:25:00Z", updated_at: "2026-11-20T01:25:15Z",
    problem: {
      mesh: { element_counts: [2, 1, 1], lengths: [1, 0.4, 0.3] },
      material: { solid_modulus: 2e11, minimum_modulus: 2e5, poisson_ratio: 0.3 },
      supports: [{ axis: "x", side: "min", directions: ["x", "y", "z"] }],
      loads: [{ kind: "face", axis: "x", side: "max", direction: "y", total: -1000 }],
      optimization: {
        volume_fraction: target, filter_radius: 0.15, penalty: 3, minimum_density: 0.001,
        move_limit: 0.2, convergence_tolerance: 0.01, max_iterations: 80,
      },
      initial_density: null,
    },
    result: {
      compliance, design_density: density, physical_density: density,
      displacements: [], reactions: [], converged: true,
      history: [{
        iteration: 1, compliance, volume_fraction: density.reduce((total, v) => total + v, 0) / density.length,
        density_change: 0.005, design_density: density, physical_density: density,
      }],
    },
  };
}

function history(...runs: RunSnapshot[]) {
  const items = runs.map(({ problem, result, ...summary }) => summary);
  const request = vi.fn(async (path: string) => {
    if (path === "/runs?limit=10") return Response.json({ items, next_cursor: null });
    const record = runs.find((entry) => path === "/runs/" + entry.run_id);
    return record ? Response.json(record) : Response.json({ detail: "Run not found" }, { status: 404 });
  });
  vi.stubGlobal("fetch", request);
  return request;
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  window.history.replaceState(null, "", "/");
});

async function picker() {
  fireEvent.click(await screen.findByRole("button", { name: "Compare runs" }));
  return within(screen.getByRole("dialog", { name: "Compare runs" }));
}

async function choose() {
  const dialog = await picker();
  fireEvent.click(dialog.getByRole("button", { name: "Select run first" }));
  fireEvent.click(dialog.getByRole("button", { name: "Select run other" }));
  fireEvent.click(dialog.getByRole("button", { name: "View comparison" }));
  return dialog;
}

describe("Saved run comparison", () => {
  it("takes two distinct selections in order and leaves the single-run workspace intact", async () => {
    const request = history(saved("one"), saved("two"), saved("three"));
    render(<App />);
    fireEvent.change(screen.getByLabelText("Volume fraction"), { target: { value: "0.37" } });
    const chooser = await picker();
    const button = chooser.getByRole("button", { name: "View comparison" });
    const one = chooser.getByRole("button", { name: "Select run one" });
    const two = chooser.getByRole("button", { name: "Select run two" });
    expect(button).toBeDisabled();
    expect(request).toHaveBeenCalledTimes(1);
    fireEvent.click(two);
    expect(button).toBeDisabled();
    expect(two).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(two);
    expect(two).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(two);
    fireEvent.click(one);
    expect(chooser.getByRole("button", { name: "Select run three" })).toBeDisabled();
    expect(chooser.getByRole("group", { name: "Run A" })).toHaveTextContent("two");
    expect(chooser.getByRole("group", { name: "Run B" })).toHaveTextContent("one");
    expect(button).toBeEnabled();
    fireEvent.click(chooser.getByRole("button", { name: "Remove A" }));
    expect(button).toBeDisabled();
    expect(chooser.getByRole("group", { name: "Run B" })).toHaveTextContent("one");
    fireEvent.click(chooser.getByRole("button", { name: "Close comparison" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByLabelText("Volume fraction")).toHaveValue(0.37);
    expect(screen.getByRole("button", { name: "Open run one" })).toBeEnabled();
  });

  it("shows the saved targets, final material use and response relative to A", async () => {
    const request = history(saved("first"), saved("other", 0.4, 6, [0.34, 0.44]));
    render(<App />);
    const pair = await choose();
    expect(await pair.findByRole("row", { name: "Material target 30% 40%" })).toBeVisible();
    expect(pair.getByRole("row", { name: "Final material 29.00% 39.00%" })).toBeVisible();
    expect(pair.getByRole("row", { name: "Compliance (N·m) 10 6" })).toBeVisible();
    expect(pair.getByRole("row", { name: "Iterations 1 1" })).toBeVisible();
    expect(pair.getByRole("row", { name: "Convergence Converged Converged" })).toBeVisible();
    expect(pair.getByText("B has 40% lower compliance than A")).toBeVisible();
    expect(pair.getByText(/10 percentage points more material/)).toBeVisible();
    expect(request.mock.calls.map(([url]) => url)).toEqual(["/runs?limit=10", "/runs/first", "/runs/other"]);
  });

  it("identifies the changed force and compares layouts without ranking different loads", async () => {
    const other = saved("other", 0.3, 20);
    other.problem.loads[0].direction = 2;
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    expect(await pair.findByText("The load changed")).toBeVisible();
    expect(pair.getByText(/A along −Y and B along −Z/)).toHaveTextContent("Compare the layouts");
    const changes = pair.getByRole("table", { name: "Changed inputs" });
    expect(changes).toHaveTextContent(/Load.*−1,000 N along Y on X max.*−1,000 N along Z on X max/);
    expect(pair.getByRole("row", { name: "Compliance (N·m) 10 20" })).toBeVisible();
    expect(pair.queryByText(/higher compliance|stiffer design|lower compliance/)).toBeNull();
    fireEvent.click(pair.getByRole("button", { name: "Swap A and B" }));
    expect(pair.getByText(/A along −Z and B along −Y/)).toBeVisible();
  });

  it("lists every changed input including point forces and a difference inside a supplied start", async () => {
    const first = saved("first");
    first.problem.initial_density = [0.2, 0.4];
    const other = saved("other", 0.4, 8, [0.37, 0.41]);
    other.problem = {
      mesh: { element_counts: [1, 2, 1], lengths: [0.2, 0.3, 1] },
      material: { solid_modulus: 3e11, minimum_modulus: 1e6, poisson_ratio: 0.25 },
      supports: [{ axis: "z", side: "min", directions: [0, 1, 2] }],
      loads: [other.problem.loads[0], { kind: "point", node: 6, direction: 0, magnitude: 25 }],
      initial_density: [0.2, 0.45],
      optimization: { volume_fraction: 0.4, filter_radius: 0.2, move_limit: 0.1, penalty: 3.5,
        minimum_density: 0.02, max_iterations: 90, convergence_tolerance: 0.009 },
    };
    history(first, other);
    render(<App />);
    const pair = await choose();
    const changes = await pair.findByRole("table", { name: "Changed inputs" });
    for (const name of [
      "Dimensions (m)", "Mesh", "Solid modulus (Pa)", "Minimum modulus (Pa)", "Poisson ratio",
      "Support", "Load", "Starting density", "Material target", "Filter radius (m)", "Move limit",
      "Penalty", "Minimum density", "Iteration limit", "Convergence tolerance",
    ]) expect(within(changes).getByRole("rowheader", { name })).toBeVisible();
    expect(changes).toHaveTextContent(/25 N along X at node 6/);
    expect(changes).toHaveTextContent(/Z min \(X, Y, Z\)/);
    expect(changes).toHaveTextContent(/Cell 2.*0\.4.*Cell 2.*0\.45/);
    expect(pair.getByText("Several inputs changed")).toBeVisible();
    expect(pair.queryByText(/higher compliance|stiffer design|lower compliance/)).toBeNull();
  });

  it("uses the same display threshold on both physical fields without changing the measurements", async () => {
    const first = saved("first");
    first.result!.design_density = first.result!.history[0].design_density = [0.05, 0.53];
    history(first, saved("other", 0.4, 6, [0.34, 0.44]));
    render(<App />);
    const pair = await choose();
    const control = await pair.findByRole("slider", { name: "Density threshold for both layouts" });
    expect(pair.getAllByRole("slider")).toHaveLength(1);
    const left = within(pair.getByRole("region", { name: "Run A" }));
    const right = within(pair.getByRole("region", { name: "Run B" }));
    expect(left.getByRole("img", { name: /showing 1 of 2/ })).toBeVisible();
    expect(right.getByRole("img", { name: /showing 2 of 2/ })).toBeVisible();
    fireEvent.change(control, { target: { value: "0.45" } });
    expect(left.getByRole("img", { name: /showing 1 of 2/ })).toBeVisible();
    expect(right.getByText("No elements meet this threshold")).toBeVisible();
    expect(pair.getByRole("row", { name: "Compliance (N·m) 10 6" })).toBeVisible();
    fireEvent.change(control, { target: { value: "0" } });
    expect(pair.getAllByRole("img", { name: /showing 2 of 2/ })).toHaveLength(2);
  });

  it("keeps a provisional layout visible while withholding a stiffness verdict", async () => {
    const other = saved("other", 0.4, 2);
    other.result!.converged = false;
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    expect(await pair.findByText("Run B has not converged")).toBeVisible();
    expect(pair.getByText(/may still change/)).toBeVisible();
    expect(pair.getByRole("row", { name: "Convergence Converged Not converged" })).toBeVisible();
    expect(pair.getByRole("row", { name: "Run status Completed Completed" })).toBeVisible();
    expect(pair.getAllByRole("img", { name: /physical density/ })).toHaveLength(2);
    expect(pair.queryByText(/stiffer design|lower compliance/)).toBeNull();
  });

  it.each([
    ["queued", "Queued", "Waiting for the solver"],
    ["running", "Running", "Calculation in progress"],
    ["cancelled", "Cancelled", "Cancelled before a result was saved"],
    ["failed", "Failed", "Solver stopped"],
    ["succeeded", "Completed", "No saved result"],
  ] as const)("explains %s without assigning a zero or a convergence verdict", async (status, label, reason) => {
    const other = saved("other");
    other.status = status;
    other.result = null;
    other.error = status === "failed" ? "Solver stopped" : null;
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    expect(await pair.findByText("Final results are incomplete")).toBeVisible();
    expect(within(pair.getByRole("region", { name: "Run B" })).getByText(reason)).toBeVisible();
    expect(pair.getByRole("row", { name: "Run status Completed " + label })).toBeVisible();
    expect(pair.getByRole("row", { name: "Final material 29.00% Unavailable" })).toBeVisible();
    expect(pair.getByRole("row", { name: "Convergence Converged Unavailable" })).toBeVisible();
    expect(pair.queryByText(/equal compliance|stiffer design/)).toBeNull();
  });

  it.each([
    ["missing last step", (r: RunSnapshot) => { r.result!.history = []; }],
    ["wrong step", (r: RunSnapshot) => { r.iteration = 3; }],
    ["missing verdict", (r: RunSnapshot) => { Reflect.deleteProperty(r.result!, "converged"); }],
    ["invalid compliance", (r: RunSnapshot) => { r.result!.compliance = NaN; }],
    ["partial density", (r: RunSnapshot) => { r.result!.physical_density = [0.6]; }],
    ["mismatched field", (r: RunSnapshot) => { r.result!.physical_density = [0.11, 0.47]; }],
    ["conflicting compliance", (r: RunSnapshot) => { r.result!.history[0].compliance = 11; }],
  ] as const)("withholds a comparison on an incomplete record (%s)", async (_, damage) => {
    const other = saved("other");
    damage(other);
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    await pair.findByRole("table", { name: "Saved results" });
    expect(pair.getByText("Final results are incomplete")).toBeVisible();
    expect(pair.queryByText(/stiffer design|equal compliance|NaN|Infinity/)).toBeNull();
    expect(pair.getByRole("region", { name: "Run B" })).toHaveTextContent(/unavailable|inconsistent/i);
  });

  it("swaps the reference, then reopens that order with fresh values after a page reload", async () => {
    const first = saved("first");
    const other = saved("other", 0.4, 6, [0.34, 0.44]);
    const request = history(first, other);
    const firstPage = render(<App />);
    const pair = await choose();
    await pair.findByText("B has 40% lower compliance than A");
    fireEvent.click(pair.getByRole("button", { name: "Swap A and B" }));
    expect(pair.getByText("B has 66.7% higher compliance than A")).toBeVisible();
    expect(pair.getByRole("row", { name: "Material target 40% 30%" })).toBeVisible();
    expect(request).toHaveBeenCalledTimes(3);
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    firstPage.unmount();
    first.result!.converged = false;
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Reopen comparison" }));
    const reopened = within(screen.getByRole("dialog", { name: "Compare runs" }));
    expect(await reopened.findByText("Run B has not converged")).toBeVisible();
    expect(reopened.getByRole("row", { name: "Compliance (N·m) 6 10" })).toBeVisible();
    expect(request.mock.calls.slice(-2).map(([url]) => url)).toEqual(["/runs/other", "/runs/first"]);
  });

  it("starts from a single result, replaces one side after a swap, and opens a single run", async () => {
    history(saved("first"), saved("other", 0.4, 6), saved("third", 0.3, 5));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run first" }));
    fireEvent.click(await screen.findByRole("button", { name: "Compare with another run" }));
    const pair = within(screen.getByRole("dialog"));
    expect(pair.getByRole("group", { name: "Run A" })).toHaveTextContent("first");
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    fireEvent.click(await pair.findByRole("button", { name: "Swap A and B" }));
    fireEvent.click(pair.getByRole("button", { name: "Change runs" }));
    expect(pair.getByRole("group", { name: "Run A" })).toHaveTextContent("other");
    fireEvent.click(pair.getByRole("button", { name: "Remove B" }));
    fireEvent.click(pair.getByRole("button", { name: "Select run third" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(await pair.findByRole("row", { name: "Compliance (N·m) 6 5" })).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "Open run B" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(await screen.findByText("third", { selector: ".run-info code" })).toBeVisible();
    expect(screen.getByRole("tab", { name: "Optimization result" })).toHaveAttribute("aria-selected", "true");
  });

  it("names the unreadable side and retries it without discarding the other selection", async () => {
    const request = history(saved("first"), saved("other", 0.4, 6));
    render(<App />);
    const pair = await picker();
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    request.mockResolvedValueOnce(Response.json({ detail: "Run not found" }, { status: 404 }));
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    const notice = await pair.findByRole("alert");
    expect(notice).toHaveTextContent(/Could not load B.*other.*Run not found/);
    expect(pair.queryByRole("table")).toBeNull();
    fireEvent.click(pair.getByRole("button", { name: "Retry B" }));
    expect(await pair.findByText("B has 40% lower compliance than A")).toBeVisible();
    expect(request.mock.calls.map(([url]) => url)).toEqual(["/runs?limit=10", "/runs/first", "/runs/other", "/runs/other"]);
  });

  it.each([
    ["a mismatched ID", (r: RunSnapshot) => { r.run_id = "first"; }, "another run"],
    ["a missing input", (r: RunSnapshot) => { Reflect.deleteProperty(r.problem.optimization, "penalty"); }, "inputs"],
    ["an absent problem", (r: RunSnapshot) => { Reflect.deleteProperty(r, "problem"); }, "inputs"],
    ["a broken load", (r: RunSnapshot) => { r.problem.loads = []; }, "inputs"],
    ["a truncated support", (r: RunSnapshot) => { Reflect.deleteProperty(r.problem.supports[0], "directions"); }, "inputs"],
  ] as const)("rejects %s and offers a new choice", async (_, damage, reason) => {
    const other = saved("other");
    const request = history(saved("first"), other);
    render(<App />);
    const pair = await picker();
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    damage(other);
    request.mockResolvedValueOnce(Response.json(other));
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(await pair.findByRole("alert")).toHaveTextContent(reason);
    expect(pair.queryByText(/equal compliance/)).toBeNull();
    fireEvent.click(pair.getByRole("button", { name: "Change runs" }));
    expect(pair.getByRole("group", { name: "Run B" })).toHaveTextContent("other");
  });

  it.each([
    [10, 9.99999999, "B’s compliance is lower by less than 0.1%"],
    [10, 10.00000001, "B’s compliance is higher by less than 0.1%"],
    [10, 10, "The two runs have equal compliance"],
    [0, 2, "A relative change needs two positive compliance values"],
    [1e-300, 1e100, "A relative change is outside the display range"],
  ] as const)("handles compliance values %s and %s without hiding the scale", async (a, b, title) => {
    history(saved("first", 0.3, a), saved("other", 0.3, b));
    render(<App />);
    const pair = await choose();
    const table = await pair.findByRole("table", { name: "Saved results" });
    expect(pair.getByText(title)).toBeVisible();
    if (a !== b) {
      const row = within(table).getByRole("row", { name: /Compliance/ });
      const [left, right] = within(row).getAllByRole("cell");
      expect(left.textContent).not.toBe(right.textContent);
    }
    expect(pair.queryByText(/Infinity|NaN/)).toBeNull();
  });

  it("can refresh an active side without resubmitting or interrupting the run", async () => {
    const other = saved("other", 0.4, 6);
    const result = other.result;
    other.status = "running";
    other.result = null;
    const request = history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    await pair.findByText("Calculation in progress");
    other.status = "succeeded";
    other.result = result;
    fireEvent.click(pair.getByRole("button", { name: "Refresh active runs" }));
    expect(await pair.findByText("B has 40% lower compliance than A")).toBeVisible();
    expect(request.mock.calls.map(([url]) => url)).toEqual(["/runs?limit=10", "/runs/first", "/runs/other", "/runs/other"]);
    expect(pair.queryByRole("button", { name: "Refresh active runs" })).toBeNull();
  });

  it("lets a visitor identify the saved inputs and reach both complete IDs", async () => {
    const first = saved("first");
    const other = saved("other");
    other.problem.loads[0].direction = "z";
    history(first, other);
    render(<App />);
    const pair = await picker();
    expect(pair.getByRole("heading", { name: "Compare runs" })).toHaveFocus();
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    expect(await within(pair.getByRole("group", { name: "Run B" })).findByText(/30%.*−1,000 N · Z/)).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(pair.getByRole("heading", { name: "Compare runs" })).toHaveFocus();
    const details = await pair.findByText("Run IDs and dates");
    fireEvent.click(details);
    const data = pair.getByRole("table", { name: "Run IDs and dates" });
    expect(within(data).getByRole("row", { name: "Run ID first other" })).toBeVisible();
  });

  it("distinguishes visible cell counts from overlap, only on the same physical grid", async () => {
    const other = saved("other", 0.3, 8, [0.46, 0.12]);
    other.problem.loads[0].direction = "z";
    const third = saved("third");
    third.problem.mesh.lengths = [2, 0.4, 0.3];
    history(saved("first"), other, third);
    render(<App />);
    const pair = await choose();
    expect(await pair.findByText("Visible in both · 0 of 2 cells")).toBeVisible();
    fireEvent.change(pair.getByRole("slider"), { target: { value: "0.1" } });
    expect(pair.getByText("Visible in both · 2 of 2 cells")).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "Change runs" }));
    fireEvent.click(pair.getByRole("button", { name: "Remove B" }));
    fireEvent.click(pair.getByRole("button", { name: "Select run third" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    await pair.findByRole("table", { name: "Saved results" });
    expect(pair.queryByText(/Visible in both/)).toBeNull();
    expect(pair.getByText(/scaled to fit/)).toBeVisible();
  });

  it("offers paired view controls only while a physical layout can be drawn", async () => {
    history(saved("first"), saved("other"));
    render(<App />);
    const pair = await choose();
    const controls = await pair.findByRole("group", { name: "Layout views" });
    expect(controls).toHaveTextContent(/Drag either.*rotate both/);
    fireEvent.click(within(controls).getByRole("button", { name: "Front" }));
    fireEvent.click(within(controls).getByRole("button", { name: "Reset views" }));
    fireEvent.change(pair.getByRole("slider"), { target: { value: "0.95" } });
    expect(pair.queryByRole("group", { name: "Layout views" })).toBeNull();
    expect(pair.getAllByText("No elements meet this threshold")).toHaveLength(2);
    fireEvent.change(pair.getByRole("slider"), { target: { value: "0.25" } });
    expect(await pair.findByRole("button", { name: "Reset views" })).toBeEnabled();
  });

  it("keeps the first choice when an older history page fails and can be retried", async () => {
    const first = saved("first");
    const other = saved("other", 0.4, 6);
    const request = history(first, other);
    request.mockResolvedValueOnce(Response.json({ items: [first], next_cursor: "older" }));
    render(<App />);
    const pair = await picker();
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    request.mockRejectedValueOnce(new Error("Page connection lost"));
    fireEvent.click(pair.getByRole("button", { name: "Load more runs" }));
    expect(await pair.findByRole("alert")).toHaveTextContent("Page connection lost");
    request.mockResolvedValueOnce(Response.json({ items: [other], next_cursor: null }));
    fireEvent.click(pair.getByRole("button", { name: "Load more runs" }));
    fireEvent.click(await pair.findByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(await pair.findByText("B has 40% lower compliance than A")).toBeVisible();
  });

  it("keeps comparisons usable when storage is unavailable and ignores a stale selection response", async () => {
    const request = history(saved("first"), saved("other", 0.4, 6), saved("slow"));
    vi.stubGlobal("localStorage", { getItem() { throw new Error("Storage blocked"); },
      setItem() { throw new Error("Storage blocked"); } });
    render(<App />);
    const pair = await picker();
    let resolve!: (response: Response) => void;
    request.mockReturnValueOnce(new Promise<Response>((done) => { resolve = done; }));
    fireEvent.click(pair.getByRole("button", { name: "Select run slow" }));
    fireEvent.click(pair.getByRole("button", { name: "Remove A" }));
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    await pair.findByText("B has 40% lower compliance than A");
    await act(async () => resolve(Response.json(saved("slow", 0.2, 900))));
    expect(pair.getByRole("row", { name: "Compliance (N·m) 10 6" })).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    expect(screen.getByText("Available until this page reloads.")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Reopen comparison" }));
    expect(await screen.findByText("B has 40% lower compliance than A")).toBeVisible();
  });

  it("updates the comparison when the selected running job finishes in the workspace", async () => {
    const first = saved("first");
    const finalResult = first.result;
    first.status = "running";
    first.result = null;
    history(first, saved("other", 0.4, 6));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run first" }));
    await screen.findByText("Result pending");
    const pair = await choose();
    await pair.findByText("Calculation in progress");
    first.status = "succeeded";
    first.result = finalResult;
    expect(await pair.findByText("B has 40% lower compliance than A", {}, { timeout: 1800 })).toBeVisible();
    expect(pair.queryByText("Calculation in progress")).toBeNull();
  });

  it("does not release a second tap onto Submit when leaving the dialog", async () => {
    const request = history(saved("first"), saved("other"));
    render(<App />);
    const pair = await choose();
    const open = await pair.findByRole("button", { name: "Open run A" });
    const tap = (target: HTMLElement, time: number) => {
      const event = createEvent.click(target, { detail: 1, clientX: 178, clientY: 438 });
      Object.defineProperty(event, "timeStamp", { value: time });
      fireEvent(target, event);
    };
    tap(open, 500);
    tap(screen.getByRole("button", { name: "Submit optimization" }), 590);
    expect(request.mock.calls.map(([url]) => url)).not.toContain("/runs");
  });

  it("can forget a shortcut without removing its runs, even after reloading", async () => {
    history(saved("first"), saved("other"));
    const view = render(<App />);
    const pair = await choose();
    await pair.findByRole("table", { name: "Saved results" });
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    fireEvent.click(screen.getByRole("button", { name: "Clear comparison shortcut" }));
    expect(screen.queryByRole("button", { name: "Reopen comparison" })).toBeNull();
    view.unmount();
    render(<App />);
    expect(await screen.findByRole("button", { name: "Open run first" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Open run other" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Reopen comparison" })).toBeNull();
  });

  it("does not attribute a change to material alone when solver settings also differ", async () => {
    const second = saved("other", 0.4, 6);
    second.problem.optimization.convergence_tolerance = 0.010000000001;
    history(saved("first"), second);
    render(<App />);
    const pair = await choose();
    const changes = await pair.findByRole("table", { name: "Changed inputs" });
    expect(within(changes).getByRole("row", { name: "Convergence tolerance 0.01 0.010000000001" })).toBeVisible();
    expect(pair.getByText("Several inputs changed")).toBeVisible();
    expect(pair.queryByText(/higher compliance|stiffer design|lower compliance/)).toBeNull();
  });

  it("keeps a broken final field away from the single-run viewer and allows the intact side to open", async () => {
    const other = saved("other");
    Reflect.deleteProperty(other.result!, "history");
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    await pair.findByText("Final results are incomplete");
    expect(pair.queryByRole("button", { name: "Open run B" })).toBeNull();
    expect(pair.getByRole("button", { name: "Open run A" })).toBeEnabled();
  });

  it("returns focus to the history trigger when Escape cancels a comparison", async () => {
    history(saved("first"), saved("other"));
    render(<App />);
    const button = await screen.findByRole("button", { name: "Compare runs" });
    button.focus();
    fireEvent.click(button);
    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();
  });

  it.each([
    ["missing final change", (r: RunSnapshot) => { Reflect.deleteProperty(r.result!.history[0], "density_change"); }],
    ["missing earlier change", (r: RunSnapshot) => {
      const rows = r.result!.history;
      rows.push({ ...rows[0], iteration: ++r.iteration });
      Reflect.deleteProperty(rows[0], "density_change");
    }],
    ["truncated history", (r: RunSnapshot) => { r.result!.history[0].iteration = r.iteration = 33; }],
    ["wrong order", (r: RunSnapshot) => {
      const rows = r.result!.history;
      rows.push({ ...rows[0], iteration: ++r.iteration });
      rows[0].iteration = 2;
    }],
    ["out of bounds", (r: RunSnapshot) => { r.problem.optimization.minimum_density = 0.15; }],
    ["conflicting volume", (r: RunSnapshot) => { r.result!.history[0].volume_fraction = 0.39; }],
    ["conflicting layout", (r: RunSnapshot) => { r.result!.physical_density = [0.46, 0.12]; }],
    ["missing design", (r: RunSnapshot) => { Reflect.deleteProperty(r.result!, "design_density"); }],
  ] as const)("protects both views from a damaged record (%s)", async (_, damage) => {
    const other = saved("other");
    damage(other);
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    await pair.findByRole("table", { name: "Saved results" });
    expect(pair.getByText("Final results are incomplete")).toBeVisible();
    expect(pair.queryByRole("button", { name: "Open run B" })).toBeNull();
    expect(pair.queryByText(/stiffer design|equal compliance|Visible in both/)).toBeNull();
    expect(pair.getAllByRole("img", { name: /physical density/ })).toHaveLength(1);
    expect(pair.getByRole("row", { name: "Final material 29.00% Unavailable" })).toBeVisible();
    expect(pair.getByRole("button", { name: "Open run A" })).toBeEnabled();
  });

  it("protects both views if the selected run becomes unreadable on a fresh detail request", async () => {
    const other = saved("other");
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    const open = await pair.findByRole("button", { name: "Open run B" });
    Reflect.deleteProperty(other.result!.history[0], "density_change");
    fireEvent.click(open);
    expect(await screen.findByText(/saved result is incomplete/i)).toBeVisible();
    expect(screen.getByRole("button", { name: "Open run first" })).toBeEnabled();
  });

  it("protects both views without rejecting a last-bit difference in the saved mean", async () => {
    const other = saved("other");
    other.result!.history[0].volume_fraction += Number.EPSILON;
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    expect(await pair.findByText("The two runs have equal compliance")).toBeVisible();
  });

  it("shows exact material fractions when distinct targets round to the same percentage", async () => {
    history(saved("first", 0.39999999999999997, 8, [0.34, 0.44]), saved("other", 0.4, 8));
    render(<App />);
    const pair = await choose();
    await pair.findByRole("table", { name: "Saved results" });
    expect(pair.getByRole("row", { name: "Material target (fraction) 0.39999999999999997 0.4" })).toBeVisible();
    expect(pair.getByText("The two runs have equal compliance")).toBeVisible();
  });

  it("reflects active polls and cancellation acknowledgements while a pair is open", async () => {
    const first = saved("first");
    first.status = "queued";
    first.iteration = 0;
    first.result = null;
    history(first, saved("other", 0.4, 6));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run first" }));
    await screen.findByText("Result pending");
    const pair = await choose();
    await pair.findByText("Waiting for the solver");
    first.status = "running";
    first.updated_at = "2026-11-20T01:25:15.000001Z";
    first.iteration = 2;
    expect(await pair.findByText("Calculation in progress", {}, { timeout: 1900 })).toBeVisible();
    expect(pair.getByRole("row", { name: "Iterations 2 1" })).toBeVisible();
    first.cancel_requested = true;
    first.updated_at = "2026-11-20T01:25:15.000002Z";
    expect(await pair.findByRole("row", { name: "Run status Cancellation requested Completed" }, { timeout: 1900 })).toBeVisible();
    expect(pair.queryByText("Waiting for the solver")).toBeNull();
  });

  it("opens a local comparison link in the requested order and keeps the two IDs in the fragment", async () => {
    const request = history(saved("first"), saved("other", 0.4, 6), saved("unused"));
    window.history.replaceState(null, "", "#compare/first/other");
    render(<App />);
    const pair = within(await screen.findByRole("dialog", { name: "Compare runs" }));
    expect(await pair.findByText("B has 40% lower compliance than A")).toBeVisible();
    expect(request.mock.calls.map(([url]) => url).sort()).toEqual(["/runs/first", "/runs/other", "/runs?limit=10"]);
    fireEvent.click(pair.getByText("Run IDs and dates"));
    const link = pair.getByRole("link", { name: "Open pair in a new tab" });
    expect(link).toHaveAttribute("href", "#compare/first/other");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    fireEvent.click(pair.getByRole("button", { name: "Swap A and B" }));
    expect(link).toHaveAttribute("href", "#compare/other/first");
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    expect(window.location.hash).toBe("#history");
    expect(screen.getByRole("button", { name: "Compare runs" })).toHaveFocus();
  });

  it.each(["#history", "#compare/first/first", "#compare/a/../b", "#compare/%2F/first", "#compare//first"])(
    "ignores a malformed local comparison link or ordinary section %s", async (hash) => {
      const request = history(saved("first"), saved("other"));
      window.history.replaceState(null, "", hash);
      render(<App />);
      await screen.findByRole("button", { name: "Compare runs" });
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(request).toHaveBeenCalledTimes(1);
    },
  );

  it.each([
    ["material target", (r: RunSnapshot) => { r.problem.optimization.volume_fraction = 30; }],
    ["density limit", (r: RunSnapshot) => { r.problem.optimization.minimum_density = -1; }],
    ["solver setting", (r: RunSnapshot) => { r.problem.optimization.max_iterations = 1.5; }],
    ["point load", (r: RunSnapshot) => { r.problem.loads = [{ kind: "point", node: 12, direction: "x", magnitude: -5 }]; }],
    ["material", (r: RunSnapshot) => { r.problem.material.minimum_modulus = r.problem.material.solid_modulus; }],
    ["initial layout", (r: RunSnapshot) => { r.problem.initial_density = [0, 0.5]; }],
  ] as const)("rejects an invalid saved %s before displaying a material comparison", async (_, damage) => {
    const other = saved("other");
    damage(other);
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    expect(await pair.findByRole("alert", {}, { timeout: 450 })).toHaveTextContent("saved inputs");
    expect(pair.queryByRole("table")).toBeNull();
    expect(pair.getByRole("button", { name: "Retry B" })).toBeEnabled();
  });

  it("keeps a reviewed conflicting volume out of the single-run detail and badge", async () => {
    const other = saved("other");
    other.result!.history[0].volume_fraction = 0.5;
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    await pair.findByText("Final results are incomplete");
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    expect(screen.getByRole("button", { name: "Open run other" })).not.toHaveTextContent("Converged");
    expect(screen.getByRole("button", { name: "Open run first" })).toHaveTextContent("Converged");
    fireEvent.click(screen.getByRole("button", { name: "Open run other" }));
    expect(await screen.findByText("The saved result is incomplete or inconsistent.")).toBeVisible();
    expect(screen.queryByText("50.00% volume")).toBeNull();
    expect(screen.getByRole("button", { name: "Open run other" })).not.toHaveTextContent("Converged");
  });

  it("keeps a reviewed partial curve accessible with a consistent final step", async () => {
    const record = saved("partial");
    record.iteration = record.result!.history[0].iteration = 8;
    history(record);
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run partial" }));
    expect(await screen.findByText("29.00% volume")).toBeVisible();
    expect(screen.getByRole("img", { name: /Convergence history across 1 recorded states/ })).toBeVisible();
  });

  it("restores the reviewed order each time a direct link opens over a swapped pair", async () => {
    history(saved("first"), saved("other", 0.4, 6));
    function navigate() {
      window.history.replaceState(null, "", "#compare/first/other");
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    }
    navigate();
    render(<App />);
    await screen.findByText("B has 40% lower compliance than A");
    fireEvent.click(screen.getByRole("button", { name: "Swap A and B" }));
    expect(screen.getByText("B has 66.7% higher compliance than A")).toBeVisible();
    act(navigate);
    expect(await screen.findByText("B has 40% lower compliance than A")).toBeVisible();
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByRole("row", { name: "Material target 30% 40%" })).toBeVisible();
  });

  it("shows enough digits when the reviewed material difference survives rounding", async () => {
    history(saved("first", 0.3, 10, [0.29996, 0.29996]), saved("other", 0.301, 6, [0.30004, 0.30004]));
    render(<App />);
    const pair = await choose();
    expect(await pair.findByText(/0.01 percentage points more/)).toBeVisible();
    expect(pair.getByRole("row", { name: "Final material 29.996% 30.004%" })).toBeVisible();
  });

  it("withdraws a stale verdict if a fresh detail read contradicts the previously inspected record", async () => {
    const first = saved("first");
    const other = saved("other");
    history(first, other);
    render(<App />);
    const pair = await choose();
    await pair.findByText("The two runs have equal compliance");
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    const row = screen.getByRole("button", { name: "Open run other" });
    expect(row).toHaveTextContent("Converged");
    other.result!.history[0].volume_fraction = 0.5;
    fireEvent.click(row);
    await screen.findByText("The saved result is incomplete or inconsistent.");
    expect(row).toHaveTextContent("Completed");
    expect(row).not.toHaveTextContent("Converged");
    expect(screen.getByRole("button", { name: "Open run first" })).toHaveTextContent("Converged");
    other.result!.history[0].volume_fraction = 0.29;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("29.00% volume")).toBeVisible();
    expect(row).toHaveTextContent("Converged");
  });

  it("releases only discarded 3D contexts after plot cleanup, including hidden layouts", async () => {
    const renderer = (await import("plotly.js-gl3d-dist-min")).default;
    history(saved("first"), saved("other"));
    render(<App />);
    const pair = await choose();
    await pair.findByRole("button", { name: "Reset views" });
    const released: string[] = [];
    function canvas(name: string, graph: HTMLElement, mode: "active" | "lost" | "unsupported") {
      const node = document.createElement("canvas");
      const gl = {
        isContextLost: () => mode === "lost",
        getExtension: (extension: string) => extension === "WEBGL_lose_context" && mode !== "unsupported"
          ? { loseContext: () => released.push(name) } : null,
      };
      Object.defineProperty(node, "getContext", { value: (type: string) => type === "webgl" ? gl : null });
      graph.append(node);
    }
    const [a, b] = pair.getAllByRole("img", { name: /physical density/ });
    canvas("A", a, "active");
    canvas("B", b, "active");
    vi.mocked(renderer.purge).mockImplementationOnce(() => {
      released.push("purged");
      a.replaceChildren();
    });
    const control = pair.getByRole("slider");
    fireEvent.change(control, { target: { value: "0.35" } });
    expect(released).toEqual([]);
    fireEvent.change(control, { target: { value: "0.95" } });
    expect(released).toEqual(["purged", "A", "B"]);
    fireEvent.change(control, { target: { value: "0.3" } });
    await pair.findByRole("button", { name: "Reset views" });
    const [left, right] = pair.getAllByRole("img", { name: /physical density/ });
    canvas("lost", left, "lost");
    canvas("unsupported", right, "unsupported");
    canvas("restored", right, "active");
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    expect(released).toEqual(["purged", "A", "B", "restored"]);
  });

  it("owns context loss recovery while a discarded plot leaves the comparison", async () => {
    history(saved("first"), saved("other", 0.4, 6));
    render(<App />);
    const pair = await choose();
    await pair.findByText("Drag either layout to rotate both");
    const [graph, other] = pair.getAllByRole("img", { name: /physical density/ });
    const canvas = document.createElement("canvas");
    const scheduleRendererRecovery = vi.fn();
    Object.defineProperty(canvas, "getContext", { value: () => null });
    canvas.addEventListener("webglcontextlost", scheduleRendererRecovery);
    graph.append(canvas);
    fireEvent(canvas, new Event("webglcontextlost", { cancelable: true }));
    expect(scheduleRendererRecovery).not.toHaveBeenCalled();
    expect(pair.getByText("B has 40% lower compliance than A")).toBeVisible();
    expect(other).toBeVisible();
    expect(pair.getByText("Drag to rotate")).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "Retry 3D view" }));
    await pair.findByText("Drag either layout to rotate both");
    expect(pair.getAllByRole("img", { name: /physical density/ })).toHaveLength(2);
  });

  it("keeps intact runs usable when one history row is unreadable and restores it on refresh", async () => {
    const first = saved("first");
    const other = saved("other");
    const third = saved("third");
    const fetch = history(first, other, third);
    fetch.mockResolvedValueOnce(Response.json({
      items: [first, { ...third, iteration: undefined }, { ...third, updated_at: "bad" }, other],
      next_cursor: null,
    }));
    render(<App />);
    expect(await screen.findByText(/Some history entries could not be read/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Open run third" })).toBeNull();
    const pair = await choose();
    await pair.findByText("The two runs have equal compliance");
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    expect(await screen.findByRole("button", { name: "Open run third" })).toBeEnabled();
    expect(screen.queryByText(/Some history entries/)).toBeNull();
  });

  it.each([
    { error: "Solver failed", cancel_requested: false },
    { error: null, cancel_requested: true },
  ])("rejects a success that conflicts with the saved lifecycle ($error, $cancel_requested)", async (flags) => {
    const other = { ...saved("other", 0.4, 6), ...flags };
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    await pair.findByRole("table", { name: "Saved results" });
    expect(pair.getByText("Final results are incomplete")).toBeVisible();
    expect(pair.getByRole("region", { name: "Run B" })).toHaveTextContent(/conflicts with/);
    expect(pair.getByRole("row", { name: "Compliance (N·m) 10 Unavailable" })).toBeVisible();
    expect(pair.queryByRole("button", { name: "Open run B" })).toBeNull();
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    fireEvent.click(screen.getByRole("button", { name: "Open run other" }));
    expect(await screen.findByText("The saved result is incomplete or inconsistent.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Open run other" })).not.toHaveTextContent("Converged");
  });

  it("follows a swap or cleared shortcut from another tab without changing the open pair", async () => {
    history(saved("first"), saved("other", 0.4, 6));
    render(<App />);
    const pair = await choose();
    await pair.findByText("B has 40% lower compliance than A");
    const key = "topolab.lastComparison.v1";
    const reversed = JSON.stringify(["other", "first"]);
    localStorage.setItem(key, reversed);
    fireEvent(window, new StorageEvent("storage", { key, newValue: reversed, storageArea: localStorage }));
    expect(pair.getByText("B has 40% lower compliance than A")).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    fireEvent.click(screen.getByRole("button", { name: "Reopen comparison" }));
    expect(await screen.findByText("B has 66.7% higher compliance than A", {}, { timeout: 500 })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Close comparison" }));
    localStorage.clear();
    fireEvent(window, new StorageEvent("storage", { key: null, storageArea: localStorage }));
    expect(screen.queryByRole("button", { name: "Reopen comparison" })).toBeNull();
    expect(screen.getByRole("button", { name: "Open run first" })).toBeEnabled();
  });

  it("explains interruption on the affected side without a stiffness comparison", async () => {
    const other = saved("other");
    other.status = "failed";
    other.error = "RunInterruptedError: process exited before run reached a terminal state";
    other.result = null;
    history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    const hint = await pair.findByText(/Calculation interrupted/);
    expect(pair.getByRole("region", { name: "Run B" })).toContainElement(hint);
    expect(pair.getByRole("row", { name: "Convergence Converged Unavailable" })).toBeVisible();
    expect(pair.queryByText(/lower compliance|stiffer design/)).toBeNull();
  });

  it("retains the provisional warning when the other run failed", async () => {
    const first = saved("first");
    first.result!.converged = false;
    const other = saved("other");
    other.status = "failed";
    other.error = "Solver stopped";
    other.result = null;
    history(first, other);
    render(<App />);
    const pair = await choose();
    await pair.findByText("Solver stopped");
    expect(pair.getByText(/Run A has not converged/)).toBeVisible();
    expect(pair.getByText(/layout may still change/)).toBeVisible();
    expect(pair.queryByText(/lower compliance|stiffer design/)).toBeNull();
    fireEvent.click(pair.getByRole("button", { name: "Swap A and B" }));
    expect(pair.getByText(/Run B has not converged/)).toBeVisible();
    expect(pair.getByRole("region", { name: "Run A" })).toHaveTextContent("Solver stopped");
  });

  it("reads the final detail when a slower active response trails a terminal history row", async () => {
    const first = saved("first");
    const other = saved("other", 0.4, 6);
    const fetch = history(first, other);
    render(<App />);
    const pair = await picker();
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    fetch.mockResolvedValueOnce(Response.json({ ...other, status: "running", result: null, iteration: 0 }));
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(await pair.findByText("B has 40% lower compliance than A", {}, { timeout: 600 })).toBeVisible();
    expect(pair.getByRole("row", { name: "Run status Completed Completed" })).toBeVisible();
    expect(fetch.mock.calls.filter(([url]) => url === "/runs/other")).toHaveLength(2);
  });

  it("keeps the other layout, threshold and focus while refreshing a running job", async () => {
    const other = saved("other", 0.4, 6);
    other.status = "running";
    other.result = null;
    const fetch = history(saved("first"), other);
    render(<App />);
    const pair = await choose();
    const refresh = await pair.findByRole("button", { name: "Refresh active runs" });
    const threshold = pair.getByRole("slider");
    fireEvent.change(threshold, { target: { value: "0.35" } });
    const layout = pair.getByRole("img", { name: /physical density/ });
    let reply!: (response: Response) => void;
    fetch.mockReturnValueOnce(new Promise<Response>((resolve) => { reply = resolve; }));
    refresh.focus();
    fireEvent.click(refresh);
    expect(layout).toBeVisible();
    expect(refresh).toHaveFocus();
    expect(refresh).toHaveAttribute("aria-busy", "true");
    fireEvent.click(refresh);
    await act(async () => reply(Response.json({ detail: "Offline" }, { status: 503 })));
    expect(await pair.findByRole("alert")).toHaveTextContent("Offline");
    expect(layout).toBeVisible();
    expect(threshold).toHaveValue("0.35");
    fireEvent.click(pair.getByRole("button", { name: "Retry B" }));
    await pair.findByRole("button", { name: "Refresh active runs" });
    expect(pair.queryByRole("alert")).toBeNull();
    expect(layout).toBeVisible();
    expect(threshold).toHaveValue("0.35");
  });

  it("ignores a delayed camera error from an old plot after the threshold restores both views", async () => {
    const renderer = (await import("plotly.js-gl3d-dist-min")).default;
    let fail!: (reason: Error) => void;
    const started = new Promise<void>((resolve) => {
      vi.mocked(renderer.relayout).mockImplementationOnce(() => new Promise((_, reject) => {
        fail = reject;
        resolve();
      }));
    });
    history(saved("first"), saved("other"));
    render(<App />);
    const pair = await choose();
    await pair.findByText("Drag either layout to rotate both");
    fireEvent.click(pair.getByRole("button", { name: "Front" }));
    await started;
    fireEvent.change(pair.getByRole("slider"), { target: { value: "0.95" } });
    expect(pair.getAllByText("No elements meet this threshold")).toHaveLength(2);
    fireEvent.change(pair.getByRole("slider"), { target: { value: "0.3" } });
    await pair.findByText("Drag either layout to rotate both");
    await act(async () => fail(new Error("Previous plot was closed")));
    expect(pair.queryByText("3D view unavailable")).toBeNull();
    expect(pair.getByText("Drag either layout to rotate both")).toBeVisible();
  });

  it("reveals saved setups on request before choosing a pair and reads chosen results afresh", async () => {
    const first = saved("first");
    const other = saved("other", 0.4, 6);
    other.problem.loads[0].direction = "z";
    const fetch = history(first, other);
    render(<App />);
    const pair = await picker();
    expect(fetch).toHaveBeenCalledTimes(1);
    fireEvent.click(pair.getByRole("button", { name: "Show setups" }));
    await pair.findByText("40% material");
    const ref = pair.getByRole("button", { name: "Select run first" });
    const side = pair.getByRole("button", { name: "Select run other" });
    expect(ref).toHaveTextContent(/30% material.*1,000 N · Y/);
    expect(side).toHaveTextContent(/40% material.*1,000 N · Z/);
    expect(pair.getByText("0 of 2 selected")).toBeVisible();
    expect(pair.getByRole("button", { name: "View comparison" })).toBeDisabled();
    expect(localStorage.length).toBe(0);
    other.result!.converged = false;
    fireEvent.click(ref);
    fireEvent.click(side);
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(await pair.findByText("Run B has not converged")).toBeVisible();
    expect(fetch.mock.calls.map(([url]) => url)).toEqual([
      "/runs?limit=10", "/runs/first", "/runs/other", "/runs/first", "/runs/other",
    ]);
  });

  it("stops the setup inspection and ignores a late response without starting the next read", async () => {
    const fetch = history(saved("first"), saved("other"));
    render(<App />);
    const pair = await picker();
    let reply!: (response: Response) => void;
    fetch.mockReturnValueOnce(new Promise<Response>((resolve) => { reply = resolve; }));
    fireEvent.click(pair.getByRole("button", { name: "Show setups" }));
    fireEvent.click(pair.getByRole("button", { name: "Stop · 1/2" }));
    await act(async () => reply(Response.json(saved("first"))));
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(pair.getAllByText("Select to see inputs")).toHaveLength(2);
    expect(pair.getByRole("button", { name: "Show setups" })).toBeEnabled();
  });

  it("retries just the unread setup and keeps successful labels", async () => {
    const fetch = history(saved("first"), saved("other", 0.4, 6));
    render(<App />);
    const pair = await picker();
    fetch.mockResolvedValueOnce(Response.json({ detail: "Busy" }, { status: 503 }));
    fireEvent.click(pair.getByRole("button", { name: "Show setups" }));
    const retry = await pair.findByRole("button", { name: "Retry setups" });
    expect(pair.getByText("40% material")).toBeVisible();
    expect(pair.getByText("Select to see inputs")).toBeVisible();
    fireEvent.click(retry);
    await pair.findByText("30% material");
    expect(pair.getByRole("button", { name: "Setups shown" })).toHaveAttribute("aria-disabled", "true");
    expect(fetch.mock.calls.map(([url]) => url)).toEqual([
      "/runs?limit=10", "/runs/first", "/runs/other", "/runs/first",
    ]);
  });

  it("limits each setup inspection to ten unread records", async () => {
    const fetch = history(...Array.from({ length: 11 }, (_, i) => saved("run-" + i)));
    render(<App />);
    const pair = await picker();
    fireEvent.click(pair.getByRole("button", { name: "Show 10 setups" }));
    const more = await pair.findByRole("button", { name: "Show setups" });
    expect(fetch).toHaveBeenCalledTimes(11);
    expect(pair.getByText("Select to see inputs")).toBeVisible();
    fireEvent.click(more);
    await pair.findByRole("button", { name: "Setups shown" });
    expect(fetch).toHaveBeenCalledTimes(12);
  });

  it("bounds automatic reads when the final record is not ready and lets the user retry", async () => {
    const other = saved("other", 0.4, 6);
    const fetch = history(saved("first"), other);
    render(<App />);
    const pair = await picker();
    fireEvent.click(pair.getByRole("button", { name: "Select run first" }));
    const active = { ...other, status: "running", result: null, iteration: 0 };
    fetch.mockResolvedValueOnce(Response.json(active)).mockResolvedValueOnce(Response.json(active));
    fireEvent.click(pair.getByRole("button", { name: "Select run other" }));
    fireEvent.click(pair.getByRole("button", { name: "View comparison" }));
    expect(await pair.findByRole("alert")).toHaveTextContent("The final record is not available yet.");
    expect(fetch).toHaveBeenCalledTimes(4);
    expect(pair.queryByRole("table")).toBeNull();
    fireEvent.click(pair.getByRole("button", { name: "Retry B" }));
    expect(await pair.findByText("B has 40% lower compliance than A")).toBeVisible();
    expect(fetch).toHaveBeenCalledTimes(5);
  });

  it.each(["history first", "details first"])("withholds a disputed terminal outcome and allows a fresh read (%s)", async (order) => {
    const first = saved("first");
    const other = saved("other", 0.4, 6);
    const cancelled = { ...other, status: "cancelled" as const, cancel_requested: true, result: null,
      updated_at: "2026-11-20T01:25:15.000001Z" };
    const fetch = history(first, other);
    const page = Response.json({ items: [first, cancelled], next_cursor: null });
    let resolve!: (response: Response) => void;
    if (order === "history first") {
      fetch.mockResolvedValueOnce(page);
    } else {
      window.history.replaceState(null, "", "#compare/first/other");
      fetch.mockReturnValueOnce(new Promise<Response>((ready) => { resolve = ready; }));
    }
    render(<App />);
    const pair = order === "history first" ? await choose() : within(await screen.findByRole("dialog"));
    if (order === "details first") {
      await pair.findByText("Checking run history…", {}, { timeout: 500 });
      expect(pair.queryByRole("table")).toBeNull();
      expect(localStorage.length).toBe(0);
      await act(async () => resolve(page));
    }
    expect(await pair.findByRole("alert", {}, { timeout: 500 })).toHaveTextContent(/disagree/);
    expect(pair.queryByText(/lower compliance/)).toBeNull();
    expect(pair.queryByRole("table")).toBeNull();
    expect(fetch).toHaveBeenCalledTimes(3);
    expect(screen.getByRole("button", { name: "Open run other" })).toHaveTextContent("Cancelled");
    fetch.mockResolvedValueOnce(Response.json(cancelled));
    fireEvent.click(pair.getByRole("button", { name: "Retry B" }));
    await pair.findByText("Cancelled before a result was saved");
    expect(pair.getByRole("row", { name: "Compliance (N·m) 10 Unavailable" })).toBeVisible();
    fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
    fireEvent.click(screen.getByRole("button", { name: "Open run other" }));
    expect(await screen.findByText(/disagree/)).toBeVisible();
    expect(screen.queryByText("39.00% volume")).toBeNull();
  });

  it("reaches healthy older runs past a whole page of missing history summaries", async () => {
    const first = saved("first");
    const other = saved("other", 0.4, 6);
    const fetch = history(first, other);
    fetch.mockResolvedValueOnce(Response.json({ items: [null, {}], next_cursor: "older" }));
    render(<App />);
    const older = await screen.findByRole("button", { name: "Load more runs" }, { timeout: 450 });
    expect(screen.getByText(/Some history entries/)).toBeVisible();
    expect(screen.queryByText("No runs yet")).toBeNull();
    fetch.mockResolvedValueOnce(Response.json({ items: [first, other], next_cursor: null }));
    fireEvent.click(older);
    const pair = await choose();
    expect(await pair.findByText("B has 40% lower compliance than A")).toBeVisible();
    expect(fetch.mock.calls[1][0]).toBe("/runs?limit=10&cursor=older");
  });

  it("can inspect later setups even when ten older reads need retries", async () => {
    const fetch = history(...Array.from({ length: 11 }, (_, i) => saved("run-" + i)));
    render(<App />);
    const pair = await picker();
    for (let i = 0; i < 10; i++) fetch.mockResolvedValueOnce(Response.json({}, { status: 503 }));
    fireEvent.click(pair.getByRole("button", { name: "Show 10 setups" }));
    fireEvent.click(await pair.findByRole("button", { name: "Show setups" }, { timeout: 700 }));
    await pair.findByText("30% material");
    expect(fetch.mock.calls.at(-1)?.[0]).toBe("/runs/run-10");
    expect(pair.getAllByText("Select to see inputs")).toHaveLength(10);
    fireEvent.click(pair.getByRole("button", { name: "Retry setups" }));
    await pair.findByRole("button", { name: "Setups shown" });
    expect(fetch).toHaveBeenCalledTimes(22);
  });

  it.each([
    { label: "extra error", update: { error: "Solver failed" } },
    { label: "fewer steps", update: { iteration: 0 } },
    { label: "more steps", update: { iteration: 2 } },
    { label: "pending cancellation", update: { cancel_requested: true } },
  ])("checks a successful detail against the original terminal summary ($label)", async ({ update }) => {
    for (const detailsFirst of [false, true]) {
      const first = saved("first");
      const other = saved("other", 0.4, 6);
      const fetch = history(first, other);
      const page = Response.json({ items: [first, { ...other, ...update }], next_cursor: null });
      let resolve!: (response: Response) => void;
      if (detailsFirst) {
        window.history.replaceState(null, "", "#compare/first/other");
        fetch.mockReturnValueOnce(new Promise<Response>((ready) => { resolve = ready; }));
      } else {
        fetch.mockResolvedValueOnce(page);
      }
      const app = render(<App />);
      const pair = detailsFirst ? within(await screen.findByRole("dialog")) : await choose();
      if (detailsFirst) {
        await pair.findByText("Checking run history…");
        await act(async () => resolve(page));
      }
      expect(await pair.findByRole("alert", {}, { timeout: 550 })).toHaveTextContent("disagree");
      expect(pair.queryByText(/lower compliance/)).toBeNull();
      expect(screen.getByRole("button", { name: "Open run other" })).not.toHaveTextContent("Converged");
      fireEvent.click(pair.getByRole("button", { name: "Close comparison" }));
      fireEvent.click(screen.getByRole("button", { name: "Open run other" }));
      await screen.findByText(/disagree/);
      expect(screen.queryByText("39.00% volume")).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
      expect(await screen.findByText("39.00% volume")).toBeVisible();
      app.unmount();
    }
  });
});

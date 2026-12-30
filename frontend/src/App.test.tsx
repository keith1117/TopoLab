import { act, createEvent, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { cancelRun, createRun, getRun, listRuns } from "./api";
import { App } from "./App";
import type { RunSnapshot, RunSummary, TopologyProblem } from "./types";

const plotlyMocks = vi.hoisted(() => ({
  convergencePurge: vi.fn(),
  convergenceReact: vi.fn(),
  densityPurge: vi.fn(),
  densityReact: vi.fn(),
}));

vi.mock("./api", () => ({
  listRuns: vi.fn(),
  getRun: vi.fn(),
  createRun: vi.fn(),
  cancelRun: vi.fn(),
}));

vi.mock("plotly.js-gl3d-dist-min", () => ({
  default: {
    purge: plotlyMocks.densityPurge,
    react: plotlyMocks.densityReact,
  },
}));

vi.mock("plotly.js-basic-dist-min", () => ({
  default: {
    purge: plotlyMocks.convergencePurge,
    react: plotlyMocks.convergenceReact,
  },
}));

const listRunsMock = vi.mocked(listRuns);
const getRunMock = vi.mocked(getRun);
const createRunMock = vi.mocked(createRun);
const cancelRunMock = vi.mocked(cancelRun);

describe("App", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("explains a fully fixed load face before submission, but accepts an intersecting face", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    createRunMock.mockResolvedValue(pendingSnapshot("side"));
    render(<App />);
    await screen.findByText("No runs yet");
    const side = screen.getByLabelText("Load face side");
    const submit = screen.getByRole("button", { name: "Submit optimization" });
    fireEvent.change(side, { target: { value: "min" } });
    fireEvent.click(submit);
    expect(side).toHaveFocus();
    expect(side).toHaveAccessibleDescription(/X min is fixed.*X max/);
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Load face axis"), { target: { value: "z" } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    fireEvent.click(submit);
    await screen.findByText("Result pending");
    expect(createRunMock.mock.calls[0][0].loads[0]).toMatchObject({ axis: "z", side: "min" });
  });

  it("explains invalid volume before focus moves and clears it on correction", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    const input = screen.getByLabelText("Volume fraction");
    fireEvent.change(input, { target: { value: "1.5" } });
    expect(input).toHaveAccessibleDescription(/must be 1 or less/);
    fireEvent.blur(input);
    expect(screen.getByRole("alert")).toBeVisible();
    fireEvent.change(input, { target: { value: "0.3" } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(input).toHaveAttribute("aria-invalid", "false");
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("rechecks terminal history after a failed poll and removes the stale cancel action", async () => {
    const running = activeSnapshot("paused", "running");
    const stopped = { ...running, status: "cancelled" as const, cancel_requested: true };
    listRunsMock.mockResolvedValueOnce({ items: [running], next_cursor: null })
      .mockResolvedValueOnce({ items: [stopped], next_cursor: null });
    getRunMock.mockResolvedValueOnce(running).mockRejectedValueOnce(new Error("Lost poll"))
      .mockResolvedValueOnce(stopped);
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run paused" });
    fireEvent.click(row);
    await screen.findByText("Lost poll", {}, { timeout: 2000 });
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    await waitFor(() => expect(row).toHaveTextContent("Cancelled"));
    expect(screen.queryByRole("button", { name: "Cancel run" })).not.toBeInTheDocument();
    expect(await screen.findByText("Run was cancelled")).toBeVisible();
    expect(screen.queryByText("Lost poll")).not.toBeInTheDocument();
    expect(cancelRunMock).not.toHaveBeenCalled();
  });

  it("uses a late cancellation snapshot on return to the same run before the next poll", async () => {
    const a = activeSnapshot("a", "running");
    const b = snapshot(summary("b"));
    listRunsMock.mockResolvedValue({ items: [a, b], next_cursor: null });
    getRunMock.mockResolvedValueOnce(a).mockResolvedValueOnce(b).mockResolvedValue(a);
    let finish!: (run: RunSnapshot) => void;
    cancelRunMock.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run a" });
    fireEvent.click(row);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Open run b" }));
    await screen.findByText("42.125");
    fireEvent.click(row);
    await screen.findByText("Result pending");
    await act(async () => finish({ ...a, status: "cancelled", cancel_requested: true }));
    expect(row).toHaveTextContent("Cancelled");
    expect(screen.getByText("Run was cancelled")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Cancel run" })).not.toBeInTheDocument();
  });

  it("keeps the newest step when an older summary arrives in the same millisecond", async () => {
    const older = { ...activeSnapshot("progress", "running"), iteration: 1,
      updated_at: "2026-09-18T05:01:00.001001Z" };
    const newer = { ...older, iteration: 2, updated_at: "2026-09-18T05:01:00.001999Z" };
    listRunsMock.mockResolvedValue({ items: [older], next_cursor: null });
    getRunMock.mockResolvedValue(newer);
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run progress" });
    fireEvent.click(row);
    await screen.findByText("Iteration 2 of 40 maximum");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Refresh runs" })); });
    expect(row).toHaveAccessibleDescription(/Iteration 2\./);
    expect(screen.getByText("Iteration 2 of 40 maximum")).toBeVisible();
  });

  it("fetches the actual final state when the server declines a late cancel with 409", async () => {
    const active = activeSnapshot("finished", "running");
    listRunsMock.mockResolvedValue({ items: [active], next_cursor: null });
    getRunMock.mockResolvedValueOnce(active).mockResolvedValueOnce(snapshot(summary("finished")));
    cancelRunMock.mockRejectedValue(Object.assign(new Error("run is already terminal"), { status: 409 }));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run finished" }));
    const cancel = await screen.findByRole("button", { name: "Cancel run" });
    await act(async () => { fireEvent.click(cancel); });
    expect(screen.queryByRole("button", { name: "Cancel run" })).not.toBeInTheDocument();
    expect(screen.getByText("Completed · Converged")).toBeVisible();
    expect(screen.queryByText("Could not cancel run")).not.toBeInTheDocument();
  });

  it("blocks cancellation as soon as the refreshed active row shows a stop request", async () => {
    const first = activeSnapshot("moving", "running");
    const stopping = { ...first, cancel_requested: true, iteration: 3, updated_at: "2026-09-18T05:01:03Z" };
    listRunsMock.mockResolvedValueOnce({ items: [first], next_cursor: null })
      .mockResolvedValue({ items: [stopping], next_cursor: null });
    getRunMock.mockResolvedValue(first);
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run moving" }));
    await screen.findByRole("button", { name: "Cancel run" });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Refresh runs" })); });
    expect(screen.getByRole("button", { name: "Cancellation requested" })).toBeDisabled();
    expect(screen.getByText("Iteration 3 of 40 maximum")).toBeVisible();
  });

  it("requires acknowledgement of large meshes and clears it if the mesh changes", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    createRunMock.mockResolvedValue(pendingSnapshot("large"));
    render(<App />);
    await screen.findByText("No runs yet");
    for (const axis of ["X", "Y", "Z"]) {
      fireEvent.change(screen.getByLabelText(`Elements ${axis}`), { target: { value: "100" } });
    }
    expect(screen.getByText(/12.87 GiB/)).toBeVisible();
    const form = screen.getByRole("form", { name: "Problem inputs" });
    fireEvent.submit(form);
    expect(createRunMock).not.toHaveBeenCalled();
    const confirm = () => screen.getByRole("checkbox", { name: /Use this large mesh/ });
    expect(confirm()).toHaveFocus();
    fireEvent.click(confirm());
    fireEvent.change(screen.getByLabelText("Elements Y"), { target: { value: "101" } });
    expect(confirm()).not.toBeChecked();
    fireEvent.click(confirm());
    fireEvent.submit(form);
    await screen.findByText("Result pending");
    expect(createRunMock).toHaveBeenCalledOnce();
    expect(createRunMock.mock.calls[0][0].mesh.element_counts).toEqual([100, 101, 100]);
  });

  it("checks the actual saved mesh on each attempt to restart with a higher limit", async () => {
    const run = snapshot(summary("huge"), Array(7300).fill(0.01), [100, 73, 1]);
    run.result!.converged = false;
    run.problem.optimization.max_iterations = run.iteration;
    listRunsMock.mockResolvedValue({ items: [summary("huge")], next_cursor: null });
    getRunMock.mockResolvedValue(run);
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run huge" }));
    const open = await screen.findByRole("button", { name: "Increase limit" });
    const input = screen.getByLabelText("New iteration limit");
    fireEvent.click(open);
    const box = screen.getByRole("checkbox", { name: "Use this large mesh" });
    fireEvent.change(input, { target: { value: "80" } });
    fireEvent.click(screen.getByRole("button", { name: "Start new run" }));
    expect(createRunMock).not.toHaveBeenCalled();
    expect(box).toHaveFocus();
    fireEvent.click(box);
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.click(open);
    expect(box).not.toBeChecked();
  });

  it("recovers a failed 3D display without rerunning or hiding the saved metrics", async () => {
    listRunsMock.mockResolvedValue({ items: [summary("graphics")], next_cursor: null });
    getRunMock.mockResolvedValue(snapshot(summary("graphics")));
    plotlyMocks.densityReact.mockRejectedValueOnce(new Error("WebGL unavailable"))
      .mockResolvedValue({ layout: { scene: {} } });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run graphics" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("3D view unavailable");
    expect(screen.getByText("42.125")).toBeVisible();
    expect(screen.queryByText(/Drag to rotate · Scroll/)).not.toBeInTheDocument();
    expect(screen.queryByRole("slider", { name: /Density threshold/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry 3D view" }));
    expect(await screen.findByText(/Drag to rotate · Scroll/)).toBeVisible();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("slider", { name: /Density threshold/ })).toBeVisible();
    expect(getRunMock).toHaveBeenCalledOnce();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it.each(["Load example", "Cancel", "Close examples"])(
    "blocks a second click on Submit after %s without blocking the next intentional click",
    async (action) => {
      listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
      createRunMock.mockResolvedValue(pendingSnapshot("deliberate"));
      render(<App />);
      await screen.findByText("No runs yet");
      fireEvent.click(screen.getByRole("button", { name: /Beam examples/ }), { detail: 1 });
      fireEvent.click(screen.getByRole("radio", { name: "More material" }));
      fireEvent.click(screen.getByRole("button", { name: action }), { detail: 1, clientX: 213, clientY: 497 });
      const submit = screen.getByRole("button", { name: "Submit optimization" });
      fireEvent.mouseDown(submit, { detail: 2 });
      fireEvent.click(submit, { detail: 2 });
      expect(createRunMock).not.toHaveBeenCalled();
      fireEvent.click(submit, { detail: 1 });
      await waitFor(() => expect(createRunMock).toHaveBeenCalledOnce());
      expect(createRunMock.mock.calls[0][0].optimization.volume_fraction).toBe(action === "Load example" ? 0.4 : 0.3);
    },
  );

  it.each(["keyboard", "later tap"])("allows a %s submission after ignoring a rapid tap at the picker", async (action) => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    createRunMock.mockResolvedValue(pendingSnapshot("keyboard"));
    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.click(screen.getByRole("button", { name: /Beam examples/ }));
    function tap(button: HTMLElement, timeStamp: number, x: number) {
      const click = createEvent.click(button, { detail: 1, clientX: x, clientY: 497 });
      Object.defineProperty(click, "timeStamp", { value: timeStamp });
      fireEvent(button, click);
    }
    tap(screen.getByRole("button", { name: "Load example" }), 1000, 216);
    const submit = screen.getByRole("button", { name: "Submit optimization" });
    tap(submit, 1100, 218);
    expect(createRunMock).not.toHaveBeenCalled();
    if (action === "keyboard") fireEvent.click(submit, { detail: 0 });
    else tap(submit, 1600, 218);
    await waitFor(() => expect(createRunMock).toHaveBeenCalledOnce());
  });

  it("recognizes inspected example inputs and keeps a different draft separate from the saved result", async () => {
    const row = summary("sideways");
    const saved = beamSnapshot(row, 0.3);
    saved.problem.loads[0].direction = "z";
    saved.problem.optimization.max_iterations = 80;
    listRunsMock.mockResolvedValue({ items: [row], next_cursor: null });
    getRunMock.mockResolvedValue(saved);
    render(<App />);
    const button = await screen.findByRole("button", { name: "Open run sideways" });
    expect(button).toHaveTextContent("Open for inputs");
    expect(getRunMock).not.toHaveBeenCalled();
    fireEvent.click(button);
    await screen.findByText("42.125");
    expect(button).toHaveAccessibleDescription(/Side load.*30%.*Z/);
    const info = screen.getByText("Run info").closest("summary")!;
    expect(info).toHaveTextContent(/Side load.*sideways/);
    expect(screen.getByRole("tab", { name: "Model setup" })).toHaveAccessibleDescription(/Draft.*30%.*−Y/);
    expect(screen.getByRole("tab", { name: "Optimization result" })).toHaveAccessibleDescription(/Saved.*30%.*−Z/);
    fireEvent.click(screen.getByRole("button", { name: /Beam examples/ }));
    fireEvent.click(screen.getByRole("radio", { name: "More material" }));
    fireEvent.click(screen.getByRole("button", { name: "Load example" }));
    expect(screen.getByRole("tab", { name: "Model setup" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Draft target 40%")).toBeVisible();
    expect(screen.getByText("Saved target 30%")).toBeVisible();
    fireEvent.click(screen.getByRole("tab", { name: "Optimization result" }));
    expect(info).toHaveTextContent(/Side load.*sideways/);
    expect(screen.getByLabelText("Load direction")).toHaveValue("y");
    expect(createRunMock).not.toHaveBeenCalled();
    expect(getRunMock).toHaveBeenCalledOnce();
  });

  it("shows only inspected setup labels and restores checked rows across cursor refreshes", async () => {
    const first = { items: [summary("one")], next_cursor: "next" };
    const last = { items: [summary("two")], next_cursor: null };
    const saved = beamSnapshot(summary("two"), 0.2);
    listRunsMock.mockResolvedValueOnce(first).mockResolvedValueOnce(last)
      .mockResolvedValueOnce(first).mockResolvedValueOnce(last);
    getRunMock.mockResolvedValue(saved);
    render(<App />);
    const more = () => screen.findByRole("button", { name: "Load more runs" });
    const second = () => screen.findByRole("button", { name: "Open run two" });
    fireEvent.click(await more());
    const row = await second();
    expect(row).toHaveTextContent("Open for inputs");
    expect(getRunMock).not.toHaveBeenCalled();
    fireEvent.click(row);
    await screen.findByText("42.125");
    expect(row).toHaveTextContent("20% material");
    expect(row).toHaveTextContent("8 × 4 × 3");
    expect(row).toHaveTextContent("−1,000 N · Y");
    expect(row).toHaveTextContent("7 / 40");
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    fireEvent.click(await more());
    expect(await second()).toHaveAccessibleDescription(/Converged.*20% material.*8 × 4 × 3.*Y/);
    expect(screen.getByRole("button", { name: "Open run one" })).toHaveTextContent("Open for inputs");
    expect(getRunMock).toHaveBeenCalledTimes(1);
  });

  it("preserves a finished view only for the same inspected version, not a replacement or another run", async () => {
    const a = summary("a");
    const b = summary("b");
    const replaced = { ...a, updated_at: "2026-09-18T05:01:00.000501Z" };
    listRunsMock.mockResolvedValueOnce({ items: [a, b], next_cursor: null })
      .mockResolvedValue({ items: [replaced, b], next_cursor: null });
    getRunMock.mockResolvedValueOnce(snapshot(a)).mockResolvedValueOnce(snapshot(replaced))
      .mockResolvedValue(snapshot(b));
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run a" });
    const slider = async () => {
      const range = await screen.findByRole("slider", { name: /Density threshold/ });
      await screen.findByText(/Drag to rotate · Scroll or pinch/);
      return range;
    };
    fireEvent.click(row);
    fireEvent.change(await slider(), { target: { value: "0.35" } });
    await screen.findByText(/Drag to rotate · Scroll or pinch/);
    fireEvent.click(screen.getByRole("tab", { name: "Model setup" }));
    fireEvent.click(row);
    expect(await slider()).toHaveValue("0.35");
    expect(getRunMock).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    await waitFor(() => expect(row).toHaveTextContent("Open for inputs"));
    fireEvent.click(row);
    expect(await slider()).toHaveValue("0.3");
    expect(getRunMock).toHaveBeenCalledTimes(2);
    fireEvent.change(await slider(), { target: { value: "0.45" } });
    await screen.findByText(/Drag to rotate · Scroll or pinch/);
    fireEvent.click(screen.getByRole("button", { name: "Open run b" }));
    expect(await slider()).toHaveValue("0.3");
    expect(getRunMock).toHaveBeenCalledTimes(3);
  });

  it("keeps fractional budgets equal in the number, percentage, slider, captions and request", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    const run = snapshot(summary("precise"));
    run.problem.optimization.volume_fraction = 0.301234;
    createRunMock.mockResolvedValue(run);
    render(<App />);
    await screen.findByText("No runs yet");
    const amount = screen.getByLabelText("Volume fraction");
    const slider = screen.getByLabelText("Target volume percentage");
    fireEvent.change(amount, { target: { value: "0.305" } });
    expect(slider).toHaveValue("30.5");
    expect(slider).toHaveAttribute("aria-valuetext", "30.5%");
    const percent = screen.getByLabelText("Material budget (%)");
    expect(percent).toHaveValue(30.5);
    fireEvent.change(percent, { target: { value: "0.4" } });
    expect(amount).toHaveValue(0.004);
    expect(slider).toHaveValue("0.4");
    expect(screen.getByText("Draft target 0.4%")).toBeVisible();
    fireEvent.change(percent, { target: { value: "30.1234" } });
    expect(slider).toHaveValue("30.1234");
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    expect(await screen.findByText("Saved target 30.1234%")).toBeVisible();
    expect(screen.getByText("30.1234%")).toBeInTheDocument();
    expect(createRunMock.mock.calls[0][0].optimization.volume_fraction).toBe(0.301234);
  });

  it("points out an invalid percentage in its own units before submitting", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    const input = screen.getByLabelText("Material budget (%)");
    fireEvent.change(input, { target: { value: "120" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    expect(input).toHaveAccessibleDescription(/100%/);
    expect(input).toHaveFocus();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it.each([
    [0.01000004, "above", false], [0.009999999, "below", true],
  ] as const)("preserves critical digits for %s without guessing a verdict", async (change, side, verdict) => {
    const run = snapshot(summary("edge"));
    run.result!.converged = verdict;
    run.result!.history[0].density_change = change;
    listRunsMock.mockResolvedValue({ items: [summary("edge")], next_cursor: null });
    getRunMock.mockResolvedValue(run);
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run edge" }));
    expect(await screen.findByText(verdict ? "Completed · Converged" : "Completed · Not converged")).toBeVisible();
    expect(screen.getByText(`Density change ${change} · ${side} tolerance 0.01`)).toBeVisible();
    expect(screen.getByText(String(change))).toBeVisible();
    expect(screen.getByText(`${side} tolerance 0.01`)).toBeVisible();
    await waitFor(() => expect(plotlyMocks.convergenceReact).toHaveBeenCalled());
    const traces = plotlyMocks.convergenceReact.mock.calls[0][1];
    expect(traces[2].text).toEqual([String(change)]);
    expect(traces[2].hovertemplate).toContain("%{text}");
  });

  it("explains what makes a design stiffer and which control only changes the view", async () => {
    listRunsMock.mockResolvedValue({ items: [summary("help")], next_cursor: null });
    getRunMock.mockResolvedValue(snapshot(summary("help")));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run help" }));
    expect(await screen.findByText(/same beam, supports and load, lower compliance means a stiffer design/)).toBeVisible();
    const slider = screen.getByRole("slider", { name: /Density threshold/ });
    expect(slider).toHaveAccessibleDescription(/Hides cells.*saved result/);
    expect(screen.getByText("Hidden cells still count in the calculation.")).toBeVisible();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("offers a smaller grid without resetting the rest of the draft or submitting it", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.change(screen.getByLabelText("Material budget (%)"), { target: { value: "33.5" } });
    fireEvent.change(screen.getByLabelText("Length X"), { target: { value: "2" } });
    for (const [axis, count] of [["X", "45"], ["Y", "18"], ["Z", "9"]]) {
      fireEvent.change(screen.getByLabelText(`Elements ${axis}`), { target: { value: count } });
    }
    expect(screen.queryByRole("checkbox", { name: "Use this large mesh" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Elements X"), { target: { value: "46" } });
    fireEvent.click(screen.getByRole("button", { name: "Use 8 × 4 × 3" }));
    expect(screen.queryByRole("checkbox", { name: "Use this large mesh" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Elements X")).toHaveFocus();
    expect(screen.getByLabelText("Elements X")).toHaveValue(8);
    expect(screen.getByLabelText("Elements Y")).toHaveValue(4);
    expect(screen.getByLabelText("Elements Z")).toHaveValue(3);
    expect(screen.getByLabelText("Length X")).toHaveValue(2);
    expect(screen.getByLabelText("Material budget (%)")).toHaveValue(33.5);
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("keeps confirmed progress and a stop request after a refresh moves the job off the page", async () => {
    const active = activeSnapshot("moving", "running");
    const requested = { ...summary("moving"), status: "running" as const, cancel_requested: true,
      iteration: 3, updated_at: "2026-09-18T05:01:00.000002Z" };
    listRunsMock.mockResolvedValueOnce({ items: [active], next_cursor: null })
      .mockResolvedValueOnce({ items: [requested], next_cursor: null })
      .mockResolvedValueOnce({ items: [summary("new")], next_cursor: "second" })
      .mockResolvedValueOnce({ items: [active], next_cursor: null });
    getRunMock.mockResolvedValueOnce(active).mockRejectedValueOnce(new Error("Lost poll"));
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run moving" });
    fireEvent.click(row);
    await screen.findByText("Lost poll", {}, { timeout: 2000 });
    const refresh = screen.getByRole("button", { name: "Refresh runs" });
    fireEvent.click(refresh);
    await screen.findByText("Iteration 3 of 40 maximum");
    fireEvent.click(refresh);
    const more = await screen.findByRole("button", { name: "Load more runs" });
    expect(screen.getByRole("button", { name: "Cancellation requested" })).toBeDisabled();
    expect(screen.getByText("Iteration 3 of 40 maximum")).toBeVisible();
    fireEvent.click(more);
    const again = await screen.findByRole("button", { name: "Open run moving" });
    expect(again).toHaveTextContent("Cancellation requested");
    expect(again).toHaveTextContent("30% material");
    expect(again).toHaveTextContent("3 / 40");
    expect(cancelRunMock).not.toHaveBeenCalled();
  });

  it.each([409, 503])("handles a late cancellation error %i after leaving and reopening the job", async (status) => {
    const active = activeSnapshot("a", "running");
    const saved = snapshot(summary("a"));
    const b = snapshot(summary("b"));
    listRunsMock.mockResolvedValue({ items: [active, b], next_cursor: null });
    getRunMock.mockResolvedValueOnce(active).mockResolvedValueOnce(b)
      .mockResolvedValueOnce(status === 409 ? saved : active)
      .mockRejectedValue(new Error("Unexpected refresh"));
    let fail!: (reason: Error) => void;
    cancelRunMock.mockReturnValueOnce(new Promise((_, reject) => { fail = reject; }));
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run a" });
    fireEvent.click(row);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Open run b" }));
    await screen.findByText("42.125");
    await act(async () => { fireEvent.click(row); });
    if (status === 409) {
      fireEvent.change(screen.getByRole("slider", { name: /Density threshold/ }), { target: { value: "0.35" } });
    }
    await act(async () => fail(Object.assign(new Error("Cancellation unavailable"), { status })));
    if (status === 409) {
      expect(getRunMock).toHaveBeenCalledTimes(3);
      expect(screen.getByText("Completed · Converged")).toBeVisible();
      expect(screen.getByRole("slider", { name: /Density threshold/ })).toHaveValue("0.35");
      expect(screen.queryByText("Cancellation unavailable")).not.toBeInTheDocument();
    } else {
      expect(screen.getByText("Cancellation unavailable")).toBeVisible();
      expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
      expect(cancelRunMock).toHaveBeenCalledOnce();
    }
  });

  it("explains a budget at the density floor next to the budget while solver settings are closed", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    const percent = screen.getByLabelText("Material budget (%)");
    const settings = screen.getByLabelText("Minimum density").closest("details")!;
    fireEvent.change(percent, { target: { value: "0.1" } });
    expect(settings).not.toHaveAttribute("open");
    expect(percent).toHaveAccessibleDescription(/greater than 0.1%.*minimum density/);
    expect(screen.getByRole("alert")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    expect(percent).toHaveFocus();
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.change(percent, { target: { value: "0.4" } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Minimum density"), { target: { value: "0.0045" } });
    expect(screen.getByLabelText("Minimum density")).toHaveAccessibleDescription(/less than volume fraction/);
  });

  it("ignores a double click that lands on another action after opening history", async () => {
    const a = summary("a");
    const b = summary("b");
    listRunsMock.mockResolvedValue({ items: [a, b], next_cursor: null });
    getRunMock.mockResolvedValueOnce(snapshot(a)).mockResolvedValueOnce(snapshot(b));
    render(<App />);
    const first = await screen.findByRole("button", { name: "Open run a" });
    const second = screen.getByRole("button", { name: "Open run b" });
    fireEvent.click(first, { detail: 1 });
    await screen.findByText("42.125");
    fireEvent.click(second, { detail: 2 });
    expect(getRunMock).toHaveBeenCalledOnce();
    expect(first).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(first, { detail: 1 });
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }), { detail: 2 });
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.click(second, { detail: 0 });
    await waitFor(() => expect(second).toHaveAttribute("aria-pressed", "true"));
    expect(getRunMock).toHaveBeenCalledTimes(2);
  });

  it("renders an empty history", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });

    render(<App />);

    expect(await screen.findByText("No runs yet")).toBeInTheDocument();
    expect(screen.getByText("Submit an optimization to see its progress and results here."))
      .toBeInTheDocument();
  });

  it("explains the draft grid and provides a result tab without running a job", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    const model = screen.getByRole("tab", { name: "Model setup", selected: true });
    const result = screen.getByRole("tab", { name: "Optimization result", selected: false });
    expect(model).toHaveAccessibleDescription("Draft target 30%");
    expect(result).toHaveAccessibleDescription("No run selected");
    expect(screen.getByText(/blue grid shows the available space/)).toBeVisible();
    expect(screen.queryByRole("slider", { name: /Density threshold/ })).not.toBeInTheDocument();
    fireEvent.click(result);
    expect(screen.getByRole("tabpanel", { name: "Optimization result" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "No result yet" })).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open run history" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: "Go to inputs" }));
    expect(model).toHaveAttribute("aria-selected", "true");
    expect(createRunMock).not.toHaveBeenCalled();
    expect(getRunMock).not.toHaveBeenCalled();
  });

  it("offers history without assuming a run, and supports keyboard tab navigation", async () => {
    listRunsMock.mockResolvedValue({ items: [summary("older")], next_cursor: null });
    render(<App />);
    await screen.findByRole("button", { name: "Open run older" });
    const model = screen.getByRole("tab", { name: "Model setup" });
    const result = screen.getByRole("tab", { name: "Optimization result" });
    model.focus();
    for (const [from, key, to] of [[model, "ArrowRight", result], [result, "Home", model],
      [model, "End", result], [result, "ArrowLeft", model], [model, "ArrowLeft", result]] as const) {
      fireEvent.keyDown(from, { key });
      expect(to).toHaveFocus();
      expect(to).toHaveAttribute("aria-selected", "true");
      expect(to).toHaveAttribute("aria-controls", screen.getByRole("tabpanel").id);
      expect(from).toHaveAttribute("tabindex", "-1");
    }
    expect(screen.getByRole("link", { name: "Open run history" })).toHaveAttribute("href", "#history");
    expect(getRunMock).not.toHaveBeenCalled();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("keeps the edited model distinct from its selected result and restores each view", async () => {
    const saved = snapshot(summary("twenty"), [0.1, 0.5], [2, 1, 1]);
    saved.problem.optimization.volume_fraction = 0.2;
    const camera = { eye: { x: 0.1, y: 0.9, z: 1.2 } };
    plotlyMocks.densityReact.mockResolvedValue({ layout: { scene: { camera } } });
    listRunsMock.mockResolvedValue({ items: [summary("twenty"), summary("next")], next_cursor: null });
    getRunMock.mockResolvedValueOnce(saved).mockResolvedValueOnce(snapshot(summary("next")));
    render(<App />);
    fireEvent.change(screen.getByLabelText("Camera view"), { target: { value: "Front · XY" } });
    fireEvent.click(await screen.findByRole("button", { name: "Open run twenty" }));
    await screen.findByText("42.125");
    const model = screen.getByRole("tab", { name: "Model setup", selected: false });
    const result = screen.getByRole("tab", { name: "Optimization result", selected: true });
    expect(model).toHaveAccessibleDescription("Draft target 30%");
    expect(result).toHaveAccessibleDescription("Saved target 20%");
    const threshold = () => screen.getByRole("slider", { name: /Density threshold/ });
    // The numeric summary can appear before the asynchronous first draw.
    await screen.findByText(/Drag to rotate · Scroll or pinch/);
    expect(plotlyMocks.densityReact).toHaveBeenCalledOnce();
    fireEvent.change(threshold(), { target: { value: "0.4" } });
    await waitFor(() => expect(plotlyMocks.densityReact).toHaveBeenCalledTimes(2));
    fireEvent.change(screen.getByLabelText("Volume fraction"), { target: { value: "0.4" } });
    expect(model).toHaveAttribute("aria-selected", "true");
    expect(model).toHaveAccessibleDescription("Draft target 40%");
    expect(screen.getByLabelText("Camera view")).toHaveValue("Front · XY");
    expect(screen.queryByRole("slider", { name: /Density threshold/ })).not.toBeInTheDocument();
    expect(result).toHaveAccessibleDescription("Saved target 20%");
    fireEvent.click(result);
    expect(threshold()).toHaveValue("0.4");
    await waitFor(() => expect(plotlyMocks.densityReact).toHaveBeenCalledTimes(3));
    expect(plotlyMocks.densityReact.mock.calls[2][2].scene.camera).toEqual(camera);
    expect(getRunMock).toHaveBeenCalledOnce();
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Open run next" }));
    await waitFor(() => expect(result).toHaveAccessibleDescription("Saved target 30%"));
    expect(threshold()).toHaveValue("0.3");
    expect(model).toHaveAccessibleDescription("Draft target 40%");
  });

  it("keeps a hidden result from replacing an edited draft when a delayed response arrives", async () => {
    let finish!: (run: RunSnapshot) => void;
    listRunsMock.mockResolvedValue({ items: [summary("pending")], next_cursor: null });
    getRunMock.mockReturnValue(new Promise(resolve => { finish = resolve; }));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run pending" }));
    fireEvent.change(screen.getByLabelText("Volume fraction"), { target: { value: "" } });
    await act(async () => finish(snapshot(summary("pending"))));
    expect(screen.getByRole("tab", { name: "Model setup", selected: true })).toHaveAccessibleDescription("Check inputs");
    expect(screen.getByText("Check the problem inputs")).toBeVisible();
    expect(plotlyMocks.densityReact).not.toHaveBeenCalled();
    expect(plotlyMocks.convergenceReact).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("tab", { name: "Optimization result" }));
    expect(await screen.findByRole("heading", { name: "3D density" })).toBeVisible();
    expect(screen.getByLabelText("Volume fraction")).toHaveValue(null);
  });

  it("keeps a running job visible from setup without showing a material value as percent complete", async () => {
    listRunsMock.mockResolvedValue({ items: [activeSnapshot("working", "running")], next_cursor: null });
    getRunMock.mockResolvedValue({ ...activeSnapshot("working", "running"), iteration: 6 });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run working" }));
    await screen.findByText("Result pending");
    fireEvent.click(screen.getByRole("tab", { name: "Model setup" }));
    const result = screen.getByRole("tab", { name: "Optimization result" });
    expect(result).toHaveAccessibleDescription("Running · step 6");
    fireEvent.click(result);
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("appends the next cursor page", async () => {
    listRunsMock
      .mockResolvedValueOnce({
        items: [summary("run-one"), summary("run-two")],
        next_cursor: "run-two",
      })
      .mockResolvedValueOnce({
        items: [summary("run-three")],
        next_cursor: null,
      });

    render(<App />);
    await screen.findByText("run-one");

    fireEvent.click(screen.getByRole("button", { name: "Load more runs" }));

    expect(await screen.findByText("run-three")).toBeInTheDocument();
    expect(listRunsMock).toHaveBeenNthCalledWith(2, "run-two");
    expect(
      screen.queryByRole("button", { name: "Load more runs" }),
    ).not.toBeInTheDocument();
  });

  it("submits a configured problem and opens the new run", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    const created = pendingSnapshot("new-run");
    createRunMock.mockResolvedValue(created);
    getRunMock.mockResolvedValue(snapshot(summary("new-run")));

    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));

    expect((await screen.findAllByText("new-run")).length).toBe(2);
    expect(screen.getByText("Result pending")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Optimization result", selected: true })).toHaveAccessibleDescription("Queued");
    expect(screen.getByText("Run new-run submitted.")).toBeInTheDocument();
    expect(createRunMock).toHaveBeenCalledWith(defaultProblem());
    expect(await screen.findByText("42.125", {}, { timeout: 2_000 })).toBeInTheDocument();
    expect(getRunMock).toHaveBeenCalledWith("new-run");
  });

  it("rejects an invalid material before submission", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });

    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.change(screen.getByLabelText("Minimum modulus (Pa)"), {
      target: { value: "300000000000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));

    expect(
      await screen.findByText("Minimum modulus must be less than solid modulus."),
    ).toBeInTheDocument();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("keeps the form available after a submission error", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    createRunMock.mockRejectedValue(new Error("volume fraction rejected"));

    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));

    expect(await screen.findByText("volume fraction rejected")).toBeInTheDocument();
    expect(screen.getByLabelText("Volume fraction")).toHaveValue(0.3);
    expect(screen.getByRole("button", { name: "Submit optimization" })).toBeEnabled();
  });

  it("loads one full result on selection", async () => {
    const run = summary("result-a");
    listRunsMock.mockResolvedValue({ items: [run], next_cursor: null });
    getRunMock.mockResolvedValue(snapshot(run));

    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Open run result-a" }),
    );

    expect(await screen.findByText("42.125")).toBeInTheDocument();
    expect(screen.getByText("50.00% volume")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Convergence history" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /Convergence history across 1 recorded states/ }),
    ).toBeInTheDocument();
    await waitFor(() => expect(plotlyMocks.convergenceReact).toHaveBeenCalledOnce());
    expect(getRunMock).toHaveBeenCalledWith("result-a");
  });

  it("cancels a queued run and renders the returned terminal state", async () => {
    const queued = activeSnapshot("queued-run", "queued");
    const cancelled = { ...queued, status: "cancelled" as const };
    let resolveCancellation: (snapshot: RunSnapshot) => void = () => undefined;
    listRunsMock.mockResolvedValue({ items: [queued], next_cursor: null });
    getRunMock.mockResolvedValue(queued);
    cancelRunMock.mockImplementation(() => new Promise((resolve) => {
      resolveCancellation = resolve;
    }));

    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Open run queued-run" }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));

    await waitFor(() => expect(cancelRunMock).toHaveBeenCalledWith("queued-run"));
    expect(
      screen.getByRole("button", { name: "Requesting cancellation…" }),
    ).toBeDisabled();
    fireEvent.click(
      screen.getByRole("button", { name: "Requesting cancellation…" }),
    );
    expect(cancelRunMock).toHaveBeenCalledOnce();
    await act(async () => resolveCancellation(cancelled));
    expect(await screen.findByText("Run was cancelled")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Cancel run" }),
    ).not.toBeInTheDocument();
  });

  it("keeps polling after cooperative cancellation is requested", async () => {
    const running = activeSnapshot("running-run", "running");
    const requested = { ...running, cancel_requested: true };
    const cancelled = { ...requested, status: "cancelled" as const };
    listRunsMock.mockResolvedValue({ items: [running], next_cursor: null });
    getRunMock
      .mockResolvedValueOnce(running)
      .mockResolvedValueOnce(cancelled);
    cancelRunMock.mockResolvedValue(requested);

    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Open run running-run" }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));

    expect(
      await screen.findByRole("button", { name: "Cancellation requested" }),
    ).toBeDisabled();
    expect(
      await screen.findByText("Run was cancelled", {}, { timeout: 2_000 }),
    ).toBeInTheDocument();
    expect(getRunMock).toHaveBeenCalledTimes(2);
  });

  it("keeps cancellation retryable after an API error", async () => {
    const running = activeSnapshot("retry-run", "running");
    listRunsMock.mockResolvedValue({ items: [running], next_cursor: null });
    getRunMock.mockResolvedValue(running);
    cancelRunMock.mockRejectedValue(new Error("cancellation service unavailable"));

    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Open run retry-run" }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));

    expect(
      await screen.findByText("cancellation service unavailable"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
  });

  it("reveals the detail panel after a small-screen selection", async () => {
    const run = summary("mobile-result");
    const scrollIntoView = vi.fn();
    window.matchMedia = vi.fn().mockReturnValue({ matches: true });
    Element.prototype.scrollIntoView = scrollIntoView;
    listRunsMock.mockResolvedValue({ items: [run], next_cursor: null });
    getRunMock.mockResolvedValue(snapshot(run));

    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Open run mobile-result" }),
    );

    await screen.findByText("42.125");
    const result = screen.getByRole("tab", { name: "Optimization result" });
    await waitFor(() => expect(result).toHaveFocus());
    expect(scrollIntoView).toHaveBeenCalledOnce();
  });

  it("labels persisted timestamps in UTC", async () => {
    listRunsMock.mockResolvedValue({
      items: [summary("utc-run")],
      next_cursor: null,
    });

    render(<App />);

    expect((await screen.findAllByText(/UTC/)).length).toBeGreaterThan(0);
  });

  it("renders and filters the final physical density field", async () => {
    const run = summary("density-result");
    const camera = { eye: { x: 2, y: 0.5, z: 0.5 } };
    plotlyMocks.densityReact.mockResolvedValue({ layout: { scene: { camera } } });
    listRunsMock.mockResolvedValue({ items: [run], next_cursor: null });
    getRunMock.mockResolvedValue(
      snapshot(run, [0.1, 0.2, 0.7, 0.8], [2, 2, 1]),
    );

    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Open run density-result" }),
    );

    expect(
      await screen.findByRole("heading", { name: "3D density" }),
    ).toBeInTheDocument();
    expect(screen.getByText("2 × 2 × 1 elements")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /showing 2 of 4 elements/ }),
    ).toBeInTheDocument();
    await waitFor(() => expect(plotlyMocks.densityReact).toHaveBeenCalledOnce());
    expect(plotlyMocks.densityReact.mock.calls[0]?.[3]).toMatchObject({
      modeBarButtonsToRemove: ["sendChartToCloud"],
    });

    fireEvent.change(screen.getByRole("slider", { name: /Density threshold/ }), {
      target: { value: "0.8" },
    });

    expect(screen.getByText("ρ ≥ 0.80")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /showing 1 of 4 elements/ }),
    ).toBeInTheDocument();
    await waitFor(() => expect(plotlyMocks.densityReact).toHaveBeenCalledTimes(2));
    expect(plotlyMocks.densityPurge).not.toHaveBeenCalled();
    expect(new Set(plotlyMocks.densityReact.mock.calls[0][1][0].intensity)).toEqual(new Set([0.7, 0.8]));
    expect(new Set(plotlyMocks.densityReact.mock.calls[1][1][0].intensity)).toEqual(new Set([0.8]));
    for (const [, traces] of plotlyMocks.densityReact.mock.calls) {
      expect(traces).toMatchObject([{
        type: "mesh3d", opacity: 1, flatshading: true, showscale: true,
        intensitymode: "vertex", cmin: 0, cmax: 1,
      }]);
    }
    expect(plotlyMocks.densityReact.mock.calls[1][2]).toMatchObject({
      uirevision: "topolab-density-camera",
      scene: { camera, xaxis: { range: [0, 2] } },
    });

    fireEvent.change(screen.getByRole("slider", { name: /Density threshold/ }), {
      target: { value: "1" },
    });
    expect(plotlyMocks.densityPurge).toHaveBeenCalledOnce();
    expect(
      screen.getByText("No elements meet this threshold"),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/drag to rotate/),
    ).not.toBeInTheDocument();
  });

  it("shows a recoverable history error", async () => {
    listRunsMock.mockRejectedValueOnce(new Error("backend unavailable"));
    listRunsMock.mockResolvedValueOnce({ items: [], next_cursor: null });

    render(<App />);

    expect(await screen.findByText("Could not load runs")).toBeInTheDocument();
    expect(screen.getByText("backend unavailable")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Optimization result" }));
    expect(screen.getByRole("heading", { name: "History unavailable" })).toBeVisible();
    expect(screen.getByRole("link", { name: "Open run history" })).toHaveAttribute("href", "#history");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    await waitFor(() => expect(listRunsMock).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("No runs yet")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "No result yet" })).toBeVisible();
  });

  it("keeps the preview, volume slider and submitted problem in sync", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    createRunMock.mockResolvedValue(pendingSnapshot("custom"));
    render(<App />);
    await screen.findByText("No runs yet");
    const setValue = (name: string, value: string) =>
      fireEvent.change(screen.getByLabelText(name), { target: { value } });
    setValue("Elements X", "11");
    setValue("Length X", "1.7");
    setValue("Load direction", "z");
    setValue("Total load (N)", "120");
    setValue("Target volume percentage", "45");
    expect(screen.getByLabelText("Volume fraction")).toHaveValue(0.45);
    expect(screen.getByRole("img", { name: /Mesh 11 by 4 by 3.*120 N along z/ })).toBeVisible();
    expect(screen.getByText("132")).toBeVisible();
    expect(screen.getByText("1.7 m")).toBeVisible();
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    const problem = defaultProblem();
    problem.mesh.element_counts[0] = 11;
    problem.mesh.lengths[0] = 1.7;
    problem.optimization.volume_fraction = 0.45;
    problem.loads = [{ kind: "face", axis: "x", side: "max", total: 120, direction: "z" }];
    await screen.findByText("Result pending");
    expect(createRunMock).toHaveBeenCalledWith(problem);
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.getByLabelText("Volume fraction")).toHaveValue(0.3);
    expect(screen.getByLabelText("Elements X")).toHaveValue(8);
    expect(screen.getByRole("button", { name: "Open run custom" })).toBeVisible();
  });

  it.each([
    ["Total load (N)", "0", "Total load must be nonzero."],
    ["Minimum density", "0.4", "Minimum density must be less than volume fraction."],
    ["Length X", "", "Enter a number for Length X."],
    ["Elements Y", "2.5", "Elements Y must be a whole number within the safe integer range."],
    ["Poisson ratio", "0.5", "Poisson ratio must be greater than −1 and less than 0.5."],
  ])("reveals and focuses invalid %s without posting", async (field, value, issue) => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    const input = screen.getByLabelText(field);
    fireEvent.change(input, { target: { value } });
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(issue);
    expect(input).toHaveFocus();
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input.closest("details")).toHaveAttribute("open");
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Mesh 8 by 4 by 3/ })).toBeVisible();
  });

  it("associates an API validation message with the corresponding input", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    createRunMock.mockRejectedValue(Object.assign(new Error("Rejected load"), {
      location: ["body", "loads", 0, "face", "total"],
    }));
    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    expect(await screen.findByText("Rejected load")).toBeVisible();
    expect(screen.getByLabelText("Total load (N)")).toHaveFocus();
    expect(screen.getByLabelText("Total load (N)")).toHaveValue(-1000);
  });

  it("keeps a saved point load and its settings separate from an editable face load", async () => {
    const old = snapshot(summary("point"));
    old.problem.loads = [{ kind: "point", node: 4, direction: 2, magnitude: 75 }];
    old.problem.initial_density = [0.5];
    old.problem.optimization.penalty = 2.25;
    listRunsMock.mockResolvedValue({ items: [summary("point")], next_cursor: null });
    getRunMock.mockResolvedValue(old);
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run point" });
    expect(row).toHaveAccessibleDescription(/Completed. Iteration 7/);
    fireEvent.click(row);
    fireEvent.click(await screen.findByText("Run info"));
    const saved = screen.getByLabelText("Saved run inputs and timing");
    expect(saved).toHaveTextContent("75 N along Z at node 4");
    expect(saved).toHaveTextContent("Supplied values");
    expect(saved).toHaveTextContent("Penalty2.25");
    fireEvent.change(screen.getByLabelText("Total load (N)"), { target: { value: "50" } });
    expect(screen.getByRole("img", { name: /50 N along y on x max/ })).toBeVisible();
    fireEvent.click(screen.getByRole("tab", { name: "Optimization result" }));
    expect(screen.getByLabelText("Saved run inputs and timing")).toHaveTextContent("75 N along Z at node 4");
    expect(screen.getByLabelText("Total load (N)")).toHaveValue(50);
    expect(getRunMock).toHaveBeenCalledOnce();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("limits only the preview grid and keeps exact setup values when changing views", async () => {
    listRunsMock.mockResolvedValue({ items: [], next_cursor: null });
    render(<App />);
    await screen.findByText("No runs yet");
    fireEvent.change(screen.getByLabelText("Elements X"), { target: { value: "10000" } });
    expect(screen.getByText("Mesh (simplified view)")).toBeVisible();
    expect(screen.getByRole("img", { name: /Mesh 10000 by 4 by 3/ })).toBeVisible();
    const camera = screen.getByRole("combobox", { name: "Camera view" });
    fireEvent.change(camera, { target: { value: "Top · XZ" } });
    expect(camera).toHaveValue("Top · XZ");
    fireEvent.click(screen.getByRole("button", { name: "Reset view" }));
    expect(camera).toHaveValue("3D view");
    expect(screen.getByLabelText("Elements X")).toHaveValue(10000);
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("ignores late detail responses and keeps the inspection open during refresh", async () => {
    const first = summary("first");
    const second = summary("second");
    listRunsMock.mockResolvedValue({ items: [first, second], next_cursor: null });
    let resolveFirst!: (run: RunSnapshot) => void;
    getRunMock.mockReturnValueOnce(new Promise((resolve) => { resolveFirst = resolve; }))
      .mockResolvedValueOnce(snapshot(second));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run first" }));
    fireEvent.click(screen.getByRole("button", { name: "Open run second" }));
    await screen.findByText("42.125");
    await act(async () => resolveFirst({ ...pendingSnapshot("first"), status: "failed" }));
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    await waitFor(() => expect(listRunsMock).toHaveBeenCalledTimes(2));
    expect(screen.getByRole("button", { name: "Open run second" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("42.125")).toBeInTheDocument();
    expect(screen.queryByText("Run failed without a result")).not.toBeInTheDocument();
  });

  it("does not let an old history refresh or detail request replace a new run", async () => {
    let resolveDetail!: (run: RunSnapshot) => void;
    let resolveRefresh!: (runs: { items: RunSummary[]; next_cursor: null }) => void;
    listRunsMock.mockResolvedValueOnce({ items: [summary("old")], next_cursor: null })
      .mockReturnValueOnce(new Promise((resolve) => { resolveRefresh = resolve; }));
    getRunMock.mockReturnValueOnce(new Promise((resolve) => { resolveDetail = resolve; }));
    createRunMock.mockResolvedValue(snapshot(summary("new")));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run old" }));
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    fireEvent.click(screen.getByRole("button", { name: "Submit optimization" }));
    await screen.findByText("42.125");
    await act(async () => {
      resolveDetail(pendingSnapshot("old"));
      resolveRefresh({ items: [summary("old")], next_cursor: null });
    });
    expect(screen.getByText("42.125")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open run new" })).toHaveAttribute("aria-pressed", "true");
  });

  it.each([
    [80, "load Reference beam from Beam examples"],
    [40, "Check Run info"],
  ] as const)("explains an interrupted %i-step run without changing the draft or retrying", async (limit, hint) => {
    const error = "RunInterruptedError: process exited before run reached a terminal state";
    const failed = { ...pendingSnapshot("lost"), status: "failed" as const, error, iteration: 4 };
    failed.problem.optimization.max_iterations = limit;
    listRunsMock.mockResolvedValue({ items: [failed], next_cursor: null });
    getRunMock.mockResolvedValue(failed);
    render(<App />);
    fireEvent.change(screen.getByLabelText("Volume fraction"), { target: { value: "0.45" } });
    fireEvent.click(await screen.findByRole("button", { name: "Open run lost" }));
    const message = await screen.findByText(/This run cannot resume/);
    expect(message).toHaveTextContent(hint);
    expect(screen.getByText(`Iteration 4 of ${limit} maximum`)).toBeVisible();
    expect(screen.getByText(error)).not.toBeVisible();
    fireEvent.click(screen.getByText("Run info"));
    expect(screen.getByText(error)).toBeVisible();
    expect(screen.getByLabelText("Volume fraction")).toHaveValue(0.45);
    expect(screen.queryByRole("button", { name: "Cancel run" })).toBeNull();
    expect(createRunMock).not.toHaveBeenCalled();
  });

  it("separates failed, cancelled and successful but unconverged runs", async () => {
    const failed = { ...pendingSnapshot("bad"), status: "failed" as const, error: "Invalid constraint" };
    const ok = snapshot(summary("limit"));
    ok.result!.converged = false;
    listRunsMock.mockResolvedValue({ items: [failed, ok], next_cursor: null });
    getRunMock.mockResolvedValueOnce(failed).mockResolvedValueOnce(ok);
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run bad" }));
    expect(await screen.findByText("Invalid constraint")).toBeInTheDocument();
    expect(screen.getByText("Run failed without a result")).toBeVisible();
    expect(screen.getByRole("tab", { name: "Optimization result", selected: true })).toHaveAccessibleDescription("Failed");
    expect(screen.queryByRole("heading", { name: "3D density" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open run limit" }));
    expect(await screen.findByText("Completed · Not converged")).toBeVisible();
    expect(screen.getByText("The run finished before meeting the tolerance.")).toBeVisible();
    expect(screen.queryByText(/Reached the .*iteration limit/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Increase limit" })).not.toBeInTheDocument();
  });

  it("uses the saved verdict even at the final step and keeps it across list refreshes", async () => {
    const final = snapshot(summary("final"));
    final.problem.optimization.max_iterations = final.iteration;
    const missing = { ...snapshot(summary("missing")), result: null };
    listRunsMock.mockResolvedValue({ items: [summary("final"), summary("missing")], next_cursor: null });
    getRunMock.mockResolvedValueOnce(final).mockResolvedValueOnce(missing);
    render(<App />);
    const row = await screen.findByRole("button", { name: "Open run final" });
    expect(row).toHaveTextContent("Completed");
    expect(getRunMock).not.toHaveBeenCalled();
    fireEvent.click(row);
    expect(await screen.findByText("Completed · Converged")).toBeVisible();
    expect(row).toHaveAccessibleDescription(/Converged. Iteration 7/);
    expect(screen.queryByRole("button", { name: "Increase limit" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Refresh runs" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Refresh runs" })).toBeEnabled());
    expect(row).toHaveTextContent("Converged");
    const other = screen.getByRole("button", { name: "Open run missing" });
    fireEvent.click(other);
    expect(await screen.findByText("No result available")).toBeVisible();
    expect(other).toHaveTextContent("Completed");
    expect(screen.queryByText("Completed · Converged")).not.toBeInTheDocument();
  });

  it("restarts explicitly with only a higher limit, preserving the saved problem and draft", async () => {
    const saved = await openLimitRun();
    const before = structuredClone(saved.problem);
    const trigger = screen.getByRole("button", { name: "Increase limit" });
    fireEvent.click(trigger);
    expect(screen.getByRole("dialog")).toHaveAccessibleDescription(/new total above 7.*starts over/);
    const limit = screen.getByLabelText("New iteration limit");
    const submit = screen.getByRole("button", { name: "Start new run" });
    for (const value of ["", "6", "7", "7.1", "9007199254740992"]) {
      fireEvent.change(limit, { target: { value } });
      fireEvent.click(submit);
      expect(screen.getByRole("alert")).toHaveTextContent("whole number greater than 7");
    }
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(createRunMock).not.toHaveBeenCalled();
    fireEvent.click(trigger);
    expect(limit).toHaveValue(null);
    fireEvent.change(limit, { target: { value: "80" } });
    let finish!: (run: RunSnapshot) => void;
    createRunMock.mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
    fireEvent.click(submit);
    expect(submit).toBeDisabled();
    fireEvent.click(submit);
    expect(createRunMock).toHaveBeenCalledOnce();
    const expected = { ...before, optimization: { ...before.optimization, max_iterations: 80 } };
    expect(createRunMock).toHaveBeenCalledWith(expected);
    expect(saved.problem).toEqual(before);
    await act(async () => finish({ ...pendingSnapshot("retry"), problem: expected }));
    expect(screen.getByRole("button", { name: "Open run retry" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Open run saved" })).toHaveTextContent("Not converged");
    expect(screen.getByLabelText("Total load (N)")).toHaveValue(50);
    expect(screen.getByText("Iteration 0 of 80 maximum")).toBeVisible();
  });

  it("keeps the old result and an editable limit after a submission error", async () => {
    await openLimitRun();
    createRunMock.mockRejectedValueOnce(new Error("Could not start solver"));
    fireEvent.click(screen.getByRole("button", { name: "Increase limit" }));
    const input = screen.getByLabelText("New iteration limit");
    fireEvent.change(input, { target: { value: "15" } });
    fireEvent.click(screen.getByRole("button", { name: "Start new run" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not start solver");
    expect(input).toBeEnabled();
    expect(input).toHaveValue(15);
    expect(screen.getByRole("button", { name: "Open run saved" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("42.125")).toBeVisible();
    expect(createRunMock).toHaveBeenCalledOnce();
  });

  it("keeps the last snapshot visible on polling failure and recovers with retry", async () => {
    const active = activeSnapshot("waiting", "running");
    listRunsMock.mockResolvedValue({ items: [active], next_cursor: null });
    getRunMock.mockResolvedValueOnce(active).mockRejectedValueOnce(new Error("Connection lost"))
      .mockResolvedValueOnce(snapshot(summary("waiting")));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run waiting" }));
    expect(await screen.findByText("Connection lost", {}, { timeout: 2_000 })).toBeVisible();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("42.125")).toBeInTheDocument();
    expect(screen.queryByText("Connection lost")).not.toBeInTheDocument();
  });

  it("cannot overwrite another inspection with a late cancellation", async () => {
    const first = activeSnapshot("cancelling", "running");
    const next = snapshot(summary("visible"));
    listRunsMock.mockResolvedValue({ items: [first, next], next_cursor: null });
    getRunMock.mockResolvedValueOnce(first).mockResolvedValueOnce(next);
    let finish!: (run: RunSnapshot) => void;
    cancelRunMock.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Open run cancelling" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Open run visible" }));
    await screen.findByText("42.125");
    await act(async () => finish({ ...first, status: "cancelled" }));
    expect(screen.getByRole("button", { name: "Open run cancelling" })).toHaveTextContent("Cancelled");
    expect(screen.getByText("42.125")).toBeInTheDocument();
  });
});

async function openLimitRun() {
  const saved = snapshot(summary("saved"));
  saved.problem.loads = [{ kind: "point", node: 4, direction: 2, magnitude: 75 }];
  saved.problem.initial_density = [0.4];
  saved.problem.optimization.volume_fraction = 0.4;
  saved.problem.optimization.max_iterations = saved.iteration;
  saved.result!.converged = false;
  saved.result!.history[0].density_change = 0.0445;
  listRunsMock.mockResolvedValue({ items: [summary("saved")], next_cursor: null });
  getRunMock.mockResolvedValue(saved);
  render(<App />);
  fireEvent.change(screen.getByLabelText("Total load (N)"), { target: { value: "50" } });
  fireEvent.click(await screen.findByRole("button", { name: "Open run saved" }));
  const notice = await screen.findByText("Reached the 7-iteration limit");
  const graph = screen.getByRole("img", { name: /physical density field/ });
  expect(notice.compareDocumentPosition(graph) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getByText("Completed · Not converged")).toBeVisible();
  expect(screen.getByText("Saved target 40%")).toBeVisible();
  expect(screen.getByText("Density change 0.0445 · tolerance 0.01")).toBeVisible();
  expect(screen.getByLabelText("Volume fraction")).toHaveValue(0.3);
  return saved;
}

function summary(runId: string): RunSummary {
  return {
    run_id: runId,
    status: "succeeded",
    iteration: 7,
    cancel_requested: false,
    error: null,
    created_at: "2026-09-18T05:00:00Z",
    updated_at: "2026-09-18T05:01:00Z",
  };
}

function beamSnapshot(run: RunSummary, target: number) {
  const problem = defaultProblem();
  problem.optimization.volume_fraction = target;
  const [x, y, z] = problem.mesh.element_counts;
  const saved = snapshot(run, Array(x * y * z).fill(target), [x, y, z]);
  saved.problem = problem;
  return saved;
}

function snapshot(
  run: RunSummary,
  density: number[] = [0.5],
  elementCounts: [number, number, number] = [1, 1, 1],
): RunSnapshot {
  return {
    ...run,
    problem: {
      ...defaultProblem(),
      mesh: {
        element_counts: elementCounts,
        lengths: elementCounts.map(Number) as [number, number, number],
      },
    },
    result: {
      design_density: density,
      physical_density: density,
      compliance: 42.125,
      displacements: [],
      reactions: [],
      converged: true,
      history: [
        {
          iteration: 7,
          compliance: 42.125,
          volume_fraction: density.reduce((sum, value) => sum + value, 0) / density.length,
          density_change: 0.0025,
          design_density: density,
          physical_density: density,
        },
      ],
    },
  };
}

function pendingSnapshot(runId: string): RunSnapshot {
  return {
    ...summary(runId),
    status: "queued",
    iteration: 0,
    problem: defaultProblem(),
    result: null,
  };
}

function activeSnapshot(
  runId: string,
  status: "queued" | "running",
): RunSnapshot {
  return {
    ...pendingSnapshot(runId),
    status,
  };
}

function defaultProblem(): TopologyProblem {
  return {
    mesh: {
      element_counts: [8, 4, 3],
      lengths: [1, 0.4, 0.3],
    },
    material: {
      solid_modulus: 2e11,
      minimum_modulus: 2e5,
      poisson_ratio: 0.3,
    },
    supports: [{
      axis: "x",
      side: "min",
      directions: ["x", "y", "z"],
    }],
    loads: [{
      kind: "face",
      axis: "x",
      side: "max",
      direction: "y",
      total: -1000,
    }],
    optimization: {
      volume_fraction: 0.3,
      filter_radius: 0.15,
      penalty: 3,
      minimum_density: 0.001,
      move_limit: 0.2,
      convergence_tolerance: 0.01,
      max_iterations: 40,
    },
    initial_density: null,
  };
}

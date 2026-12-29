import { hasSavedInputs } from "./savedInputs";
import type { RunPage, RunSnapshot, RunSummary, TopologyProblem } from "./types";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

function validSummary(run: RunSummary) {
  return typeof run?.run_id === "string" && run.run_id.trim().length > 0 &&
    Number.isSafeInteger(run.iteration) && run.iteration >= 0 &&
    ["queued", "running", "failed", "cancelled", "succeeded"].includes(run.status) &&
    typeof run.cancel_requested === "boolean" && (run.error === null || typeof run.error === "string") &&
    typeof run.updated_at === "string" && typeof run.created_at === "string" &&
    Number.isFinite(Date.parse(run.updated_at)) && Number.isFinite(Date.parse(run.created_at));
}

export async function listRuns(cursor?: string): Promise<RunPage & { incomplete?: boolean }> {
  const query = new URLSearchParams({ limit: "10" });
  if (cursor) query.set("cursor", cursor);
  const page = await requestJson<RunPage>(`/runs?${query.toString()}`);
  if (!Array.isArray(page?.items) || (page.next_cursor !== null && typeof page.next_cursor !== "string")) {
    throw new Error("The run history page is incomplete.");
  }
  // A damaged row must not hide unrelated saved runs or supply a cached verdict.
  const items = page.items.filter(validSummary).map(({ run_id, status, iteration, cancel_requested, error, created_at, updated_at }) =>
    ({ run_id, status, iteration, cancel_requested, error, created_at, updated_at }));
  const incomplete = items.length !== page.items.length;
  if (incomplete && !items.length && !page.next_cursor) throw new Error("The saved history entries could not be read.");
  return { items, next_cursor: page.next_cursor, incomplete };
}

export async function getRun(runId: string, signal?: AbortSignal): Promise<RunSnapshot> {
  const run = await requestJson<RunSnapshot>(`/runs/${encodeURIComponent(runId)}`, { signal });
  if (run?.run_id !== runId) throw new Error("The response belongs to another run.");
  if (!hasSavedInputs(run.problem)) throw new Error("The saved inputs are incomplete.");
  if (!validSummary(run)) throw new Error("The saved run details are incomplete.");
  return run;
}

export async function createRun(problem: TopologyProblem): Promise<RunSnapshot> {
  const body = JSON.stringify(problem);
  try {
    return await requestJson<RunSnapshot>("/runs", { method: "POST", body });
  } catch (error) {
    // A lost response can still mean the server accepted the run.
    const hint = "Submission unconfirmed. Refresh run history before retrying.";
    if (error instanceof TypeError || error instanceof SyntaxError) {
      throw new Error(hint, { cause: error });
    }
    if (error instanceof Error && "status" in error && (error.status === 502 || error.status === 504)) {
      const message = `HTTP ${error.status}. ${hint}`;
      throw Object.assign(new Error(message, { cause: error }), { status: error.status });
    }
    throw error;
  }
}

export async function cancelRun(runId: string): Promise<RunSnapshot> {
  return requestJson<RunSnapshot>(
    `/runs/${encodeURIComponent(runId)}/cancel`,
    { method: "POST" },
  );
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...init.headers,
    },
  });
  if (!response.ok) {
    let location: unknown;
    let detail = `Request failed with status ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      detail = formatErrorDetail(payload.detail) ?? detail;
      if (response.status === 422 && Array.isArray(payload.detail)) {
        location = payload.detail[0]?.loc;
      }
    } catch {
      // Keep the status-based message when the response is not JSON.
    }
    throw Object.assign(new Error(detail), { location, status: response.status });
  }
  return (await response.json()) as T;
}

function formatErrorDetail(detail: unknown): string | null {
  if (typeof detail === "string") {
    return detail;
  }
  if (!Array.isArray(detail)) {
    return null;
  }
  const messages = detail.flatMap((item) => {
    if (!item || typeof item !== "object" || !("msg" in item)) {
      return [];
    }
    const message = String(item.msg);
    if (!("loc" in item) || !Array.isArray(item.loc)) {
      return [message];
    }
    const location = (item.loc as unknown[])
      .filter((part: unknown) => part !== "body")
      .map(String)
      .join(" → ");
    return [location ? `${location}: ${message}` : message];
  });
  return messages.length > 0 ? messages.join("; ") : null;
}

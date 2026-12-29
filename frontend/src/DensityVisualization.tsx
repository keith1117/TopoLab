import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { Config, Data, Layout, PlotlyHTMLElement } from "plotly.js-dist-min";

import { buildDensitySurface } from "./densityMesh";
import { homeCamera, type linkedViews } from "./linkedViews";
import type { MeshDefinition } from "./types";

export const DEFAULT_THRESHOLD = 0.3;
const densityColors: [number, string][] = [
  [0, "#dbe8ff"],
  [0.35, "#73a4ff"],
  [0.7, "#2767dc"],
  [1, "#102d62"],
];
const stops = densityColors.map(([value, color]) => `${color} ${value * 100}%`);
export const densityGradient = `linear-gradient(90deg, ${stops.join(", ")})`;

// A pair of plots starts together. Share the pending import and allow a retry on failure.
let renderer: Promise<typeof import("plotly.js-gl3d-dist-min")> | undefined;
function loadRenderer() {
  return renderer ??= import("plotly.js-gl3d-dist-min").catch((error: unknown) => {
    renderer = undefined;
    throw error;
  });
}

interface DensityVisualizationProps {
  active: boolean;
  density: readonly number[];
  mesh: MeshDefinition;
  sharedThreshold?: number;
  views?: ReturnType<typeof linkedViews>;
}

export function DensityThreshold({ threshold, onChange, shared, children }: {
  threshold: number;
  onChange: (value: number) => void;
  shared?: boolean;
  children?: React.ReactNode;
}) {
  const id = shared ? "pair-threshold" : "density-threshold";
  return (
    <div className="density-toolbar">
      <label htmlFor={id}>
        <span>
          Density threshold{shared && " · both layouts"}
          <small>Hidden cells still count in the calculation.</small>
        </span>
        <output htmlFor={id}>ρ ≥ {threshold.toFixed(2)}</output>
      </label>
      <input
        id={id}
        aria-describedby={`${id}-help`}
        aria-label={shared ? "Density threshold for both layouts" : undefined}
        type="range"
        min="0"
        max="1"
        step="0.05"
        value={threshold}
        style={{ backgroundSize: `${threshold * 100}% 100%` }}
        onChange={(event) => onChange(Number(event.target.value))}
      />
      <span id={`${id}-help`} className="sr-only">Hides cells below this density without changing the saved result.</span>
      {children}
    </div>
  );
}

export function DensityVisualization({
  active,
  density,
  mesh,
  sharedThreshold,
  views,
}: DensityVisualizationProps) {
  const graphRef = useRef<HTMLDivElement>(null);
  const disconnect = useRef<(() => void) | null>(null);
  const plotted = useRef<PlotlyHTMLElement | null>(null);
  const lastCamera = useRef<NonNullable<Layout["scene"]>["camera"]>(undefined);
  const plotly = useRef<typeof import("plotly.js-gl3d-dist-min").default | null>(null);
  const [compact, setCompact] = useState(false);
  const [ownThreshold, setThreshold] = useState(DEFAULT_THRESHOLD);
  const threshold = sharedThreshold ?? ownThreshold;
  const shared = sharedThreshold !== undefined;
  const [renderState, setRenderState] = useState<"idle" | "loading" | "ready">(
    "idle",
  );
  const [renderError, setRenderError] = useState<string | null>(null);
  const surfaceResult = useMemo(() => {
    if (!active) return { error: null, surface: null };
    try {
      return {
        error: null,
        surface: buildDensitySurface(
          mesh.element_counts,
          mesh.lengths,
          density,
          threshold,
        ),
      };
    } catch (error) {
      return {
        error: errorMessage(error),
        surface: null,
      };
    }
  }, [active, density, mesh.element_counts, mesh.lengths, threshold]);

  const visible = !!surfaceResult.surface?.visibleElements && renderError === null;

  // A tab switch releases WebGL. The selected run owns its camera and threshold
  // until a different record replaces it.
  useLayoutEffect(() => {
    const graph = graphRef.current;
    if (!graph || !visible) return;
    const resize = () => {
      if (graph.clientWidth) setCompact(graph.clientWidth < 520);
    };
    resize();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
    observer?.observe(graph);
    const lost = (event: Event) => {
      // Retry mounts a new plot. Plotly's own recovery would run after purge.
      event.stopPropagation();
      setRenderError("The browser lost its WebGL connection.");
    };
    graph.addEventListener("webglcontextlost", lost, true);
    return () => {
      graph.removeEventListener("webglcontextlost", lost, true);
      observer?.disconnect();
      lastCamera.current = plotted.current?.layout.scene?.camera ?? lastCamera.current;
      disconnect.current?.();
      disconnect.current = null;
      // Purge removes the canvases but can leave their GPU contexts live
      // until garbage collection, evicting another run's still-visible plot.
      const contexts = Array.from(graph.querySelectorAll("canvas"), (canvas) =>
        canvas.getContext("webgl") ?? canvas.getContext("webgl2"));
      plotly.current?.purge(graph);
      for (const gl of contexts) {
        if (gl && !gl.isContextLost()) gl.getExtension("WEBGL_lose_context")?.loseContext();
      }
      plotted.current = null;
    };
  }, [visible]);

  useEffect(() => {
    const graph = graphRef.current;
    const surface = surfaceResult.surface;
    if (!graph || !surface || !visible) {
      setRenderState("idle");
      return;
    }

    let disposed = false;
    setRenderState("loading");

    void loadRenderer()
      .then(async (module) => {
        if (disposed) return;
        plotly.current = module.default;
        // Orthogonal views put several ticks in the same screen position.
        const layout = plotLayout(compact || shared, mesh.lengths);
        const camera = plotted.current?.layout.scene?.camera ?? lastCamera.current;
        if (views && layout.scene) {
          Object.assign(layout.scene, views.scene(mesh.lengths));
          layout.margin = { t: 10, r: 12, b: 12, l: 12 };
        } else if (camera && layout.scene) layout.scene.camera = camera;
        const rendered = await module.default.react(
          graph,
          [meshTrace(surface, compact, !shared)],
          layout,
          plotConfig(shared),
        );
        if (!disposed) {
          // The GL3D distribution can resolve with a placeholder instead of rejecting.
          if (graph.querySelector(".no-webgl")) throw new Error("This browser could not start WebGL.");
          if (views && !disconnect.current) {
            disconnect.current = views.connect(rendered, module.default, mesh.lengths,
              (error) => setRenderError(errorMessage(error)));
          }
          plotted.current = rendered;
          setRenderState("ready");
        }
      })
      .catch((error: unknown) => {
        if (!disposed) {
          setRenderError(errorMessage(error));
          setRenderState("idle");
        }
      });

    return () => {
      disposed = true;
    };
  }, [surfaceResult.surface, compact, mesh.lengths, visible, shared, views]);

  if (surfaceResult.error) {
    return (
      <div className="density-error" role="alert">
        <strong>Density field unavailable</strong>
        <p>{surfaceResult.error}</p>
      </div>
    );
  }

  const surface = surfaceResult.surface;
  if (!surface) {
    return null;
  }

  if (renderError !== null) {
    return (
      <div className="density-fallback" role="alert">
        <strong>3D view unavailable</strong>
        <p>{shared ? "Saved values are still available below. Retry here or enable WebGL."
          : "Your results and curves are still available. Retry here or use a browser with WebGL enabled."}</p>
        <button type="button" className="secondary" onClick={() => setRenderError(null)}>Retry 3D view</button>
        <details><summary>Technical details</summary><p>{renderError}</p></details>
      </div>
    );
  }

  const counts = (
    <div className="density-counts" aria-live="polite">
      <strong>{surface.visibleElements.toLocaleString()}</strong>
      <span>of {surface.totalElements.toLocaleString()} elements shown</span>
    </div>
  );

  return (
    <div className="density-visualization">
      {!shared && <DensityThreshold threshold={threshold} onChange={setThreshold}>{counts}</DensityThreshold>}

      {surface.visibleElements === 0 ? (
        <div className="density-empty">
          <span aria-hidden="true">ρ</span>
          <strong>No elements meet this threshold</strong>
          <p>Lower the density threshold to reveal the final physical field.</p>
        </div>
      ) : (
        <div className="density-stage">
          <div
            ref={graphRef}
            className="density-plot"
            role="img"
            aria-label={`Interactive 3D physical density field showing ${surface.visibleElements} of ${surface.totalElements} elements`}
          />
          {renderState === "loading" && (
            <div className="density-loading" role="status">
              Preparing 3D field…
            </div>
          )}
        </div>
      )}
      {shared ? counts : <p className="density-note">
        {surface.visibleElements > 0 && renderState === "ready" && "Drag to rotate · Scroll or pinch to zoom"}
      </p>}
    </div>
  );
}

function meshTrace(surface: ReturnType<typeof buildDensitySurface>, compact: boolean, showscale: boolean): Data {
  return {
    type: "mesh3d",
    x: surface.x,
    y: surface.y,
    z: surface.z,
    i: surface.i,
    j: surface.j,
    k: surface.k,
    intensity: surface.intensity,
    intensitymode: "vertex",
    cmin: 0,
    cmax: 1,
    colorscale: densityColors,
    flatshading: true,
    // Density is encoded in colour. A translucent mesh can show rear faces through solid cells.
    opacity: 1,
    showscale,
    hovertemplate:
      "x %{x:.3g}<br>y %{y:.3g}<br>z %{z:.3g}<br>ρ %{intensity:.3f}<extra></extra>",
    colorbar: {
      title: { text: compact ? "ρ" : "Density ρ", font: { color: "#33425a", size: 11 } },
      thickness: compact ? 9 : 12,
      xpad: compact ? 3 : 10,
      len: 0.68,
      outlinewidth: 0,
      tickfont: { color: "#5f6f84", size: 10 },
    },
    lighting: {
      ambient: 0.48,
      diffuse: 0.72,
      fresnel: 0.035,
      roughness: 0.88,
      specular: 0.07,
    },
    lightposition: { x: -380, y: 600, z: -1 },
  };
}

function plotLayout(compact: boolean, lengths: MeshDefinition["lengths"]): Partial<Layout> {
  const axis = {
    backgroundcolor: "rgba(0, 0, 0, 0)",
    color: "#718096",
    gridcolor: "#d9e0e8",
    showbackground: false,
    showticklabels: !compact,
    nticks: 4,
    tickfont: { size: 11 },
    zerolinecolor: "#c5ceda",
  } as const;
  return {
    autosize: true,
    margin: { t: 16, r: 16, b: 22, l: 12 },
    paper_bgcolor: "rgba(0, 0, 0, 0)",
    plot_bgcolor: "rgba(0, 0, 0, 0)",
    font: { family: "system-ui, sans-serif", color: "#33425a" },
    scene: {
      aspectmode: "data",
      camera: structuredClone(homeCamera),
      xaxis: { ...axis, title: { text: "x" }, range: [0, lengths[0]] },
      yaxis: { ...axis, title: { text: "y" }, range: [0, lengths[1]] },
      zaxis: { ...axis, title: { text: "z" }, range: [0, lengths[2]] },
    },
    showlegend: false,
    uirevision: "topolab-density-camera",
  };
}

function plotConfig(shared: boolean): Partial<Config> {
  return {
    displaylogo: false,
    displayModeBar: shared ? false : "hover",
    modeBarButtonsToRemove: ["sendChartToCloud"],
    responsive: true,
    scrollZoom: true,
    toImageButtonOptions: {
      filename: "topolab-density",
      format: "png",
      scale: 2,
    },
  };
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Unexpected visualization failure";
}

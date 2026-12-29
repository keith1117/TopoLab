import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { Config, Data, Layout, PlotlyHTMLElement } from "plotly.js-dist-min";

import { buildDensitySurface } from "./densityMesh";
import type { MeshDefinition } from "./types";

const DEFAULT_THRESHOLD = 0.3;

interface DensityVisualizationProps {
  active: boolean;
  density: readonly number[];
  mesh: MeshDefinition;
}

export function DensityVisualization({
  active,
  density,
  mesh,
}: DensityVisualizationProps) {
  const graphRef = useRef<HTMLDivElement>(null);
  const plotted = useRef<PlotlyHTMLElement | null>(null);
  const lastCamera = useRef<NonNullable<Layout["scene"]>["camera"]>(undefined);
  const plotly = useRef<typeof import("plotly.js-gl3d-dist-min").default | null>(null);
  const [compact, setCompact] = useState(false);
  const [threshold, setThreshold] = useState(DEFAULT_THRESHOLD);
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
    const lost = () => setRenderError("The browser lost its WebGL connection.");
    graph.addEventListener("webglcontextlost", lost, true);
    return () => {
      graph.removeEventListener("webglcontextlost", lost, true);
      observer?.disconnect();
      lastCamera.current = plotted.current?.layout.scene?.camera ?? lastCamera.current;
      plotly.current?.purge(graph);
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

    void import("plotly.js-gl3d-dist-min")
      .then(async (module) => {
        if (disposed) return;
        plotly.current = module.default;
        const layout = plotLayout(compact, mesh.lengths);
        const camera = plotted.current?.layout.scene?.camera ?? lastCamera.current;
        if (camera && layout.scene) layout.scene.camera = camera;
        const rendered = await module.default.react(
          graph,
          [meshTrace(surface, compact)],
          layout,
          plotConfig(),
        );
        if (!disposed) {
          // The GL3D distribution can resolve with a placeholder instead of rejecting.
          if (graph.querySelector(".no-webgl")) throw new Error("This browser could not start WebGL.");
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
  }, [surfaceResult.surface, compact, mesh.lengths, visible]);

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
        <p>Your results and curves are still available. Retry here or use a browser with WebGL enabled.</p>
        <button type="button" className="secondary" onClick={() => setRenderError(null)}>Retry 3D view</button>
        <details><summary>Technical details</summary><p>{renderError}</p></details>
      </div>
    );
  }

  return (
    <div className="density-visualization">
      <div className="density-toolbar">
        <label htmlFor="density-threshold">
          <span>
            Density threshold
            <small>Hidden cells still count in the calculation.</small>
          </span>
          <output htmlFor="density-threshold">ρ ≥ {threshold.toFixed(2)}</output>
        </label>
        <input
          id="density-threshold"
          aria-describedby="density-help"
          type="range"
          min="0"
          max="1"
          step="0.05"
          value={threshold}
          style={{ backgroundSize: `${threshold * 100}% 100%` }}
          onChange={(event) => setThreshold(Number(event.target.value))}
        />
        <span id="density-help" className="sr-only">Hides cells below this density without changing the saved result.</span>
        <div className="density-counts" aria-live="polite">
          <strong>{surface.visibleElements.toLocaleString()}</strong>
          <span>of {surface.totalElements.toLocaleString()} elements shown</span>
        </div>
      </div>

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
      <p className="density-note">
        {surface.visibleElements > 0 && renderState === "ready" && "Drag to rotate · Scroll or pinch to zoom"}
      </p>
    </div>
  );
}

function meshTrace(surface: ReturnType<typeof buildDensitySurface>, compact: boolean): Data {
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
    colorscale: [
      [0, "#dbe8ff"],
      [0.35, "#73a4ff"],
      [0.7, "#2767dc"],
      [1, "#102d62"],
    ],
    flatshading: true,
    // Density is encoded in colour. A translucent mesh can show rear faces through solid cells.
    opacity: 1,
    showscale: true,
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
      camera: {
        eye: { x: 1.1, y: 0.74, z: 1.78 },
        up: { x: 0, y: 1, z: 0 },
        projection: { type: "orthographic" },
      },
      xaxis: { ...axis, title: { text: "x" }, range: [0, lengths[0]] },
      yaxis: { ...axis, title: { text: "y" }, range: [0, lengths[1]] },
      zaxis: { ...axis, title: { text: "z" }, range: [0, lengths[2]] },
    },
    showlegend: false,
    uirevision: "topolab-density-camera",
  };
}

function plotConfig(): Partial<Config> {
  return {
    displaylogo: false,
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

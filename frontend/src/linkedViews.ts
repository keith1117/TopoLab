import type { Layout, PlotlyHTMLElement, PlotRelayoutEvent } from "plotly.js-dist-min";

import type { MeshDefinition } from "./types";

type Scene = NonNullable<Layout["scene"]>;
type Camera = NonNullable<Scene["camera"]>;
type Lengths = MeshDefinition["lengths"];
type Renderer = typeof import("plotly.js-gl3d-dist-min").default;
type ViewEvent = PlotRelayoutEvent & {
  "scene.camera"?: Camera;
  "scene.aspectratio"?: Required<NonNullable<Scene["aspectratio"]>>;
};

export const homeCamera: Camera = {
  eye: { x: 1.1, y: 0.74, z: 1.78 },
  up: { x: 0, y: 1, z: 0 },
  projection: { type: "orthographic" },
};
const initialScale = 2.15;

// Plotly reports rotation as a camera and orthographic zoom as an aspect ratio.
// Share the orientation and zoom, never a second problem's physical proportions.
export function linkedViews(onCount: (count: number) => void) {
  let camera = homeCamera;
  let scale = initialScale;
  const listeners = new Set<() => void>();

  function scene(lengths: Lengths) {
    // Size by the whole domain. Using the surviving surface's extents can
    // stretch a beam when a threshold removes its outer cells.
    const [x, y, z] = lengths.map((length) => length / Math.hypot(...lengths) * scale);
    return { camera: structuredClone(camera), aspectmode: "manual" as const, aspectratio: { x, y, z } };
  }

  function connect(graph: PlotlyHTMLElement, renderer: Renderer, lengths: Lengths, fail: (error: unknown) => void) {
    let frame = 0;
    let applying = false;
    function apply() {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        const view = scene(lengths);
        const patch: ViewEvent = { "scene.camera": view.camera, "scene.aspectratio": view.aspectratio };
        applying = true;
        void renderer.relayout(graph, patch).catch((error: unknown) => {
          // A threshold change may have replaced this plot while the draw was pending.
          if (listeners.has(apply)) fail(error);
        }).finally(() => { applying = false; });
      });
    }
    function move(event: ViewEvent) {
      if (applying || !listeners.has(apply)) return;
      const ratio = event["scene.aspectratio"];
      const orientation = event["scene.camera"];
      if (!orientation && !ratio) return;
      if (orientation) camera = structuredClone(orientation);
      if (ratio) scale = Math.hypot(ratio.x, ratio.y, ratio.z);
      for (const other of listeners) if (other !== apply) other();
    }

    graph.on("plotly_relayouting", move);
    graph.on("plotly_relayout", move);
    listeners.add(apply);
    onCount(listeners.size);
    return () => {
      // Plotly.purge releases the graph's own event handlers.
      cancelAnimationFrame(frame);
      listeners.delete(apply);
      onCount(listeners.size);
    };
  }

  function face(view: "home" | "front" | "top" | "end") {
    camera = view === "home" ? homeCamera : {
      eye: { x: view === "end" ? 2 : 0, y: view === "top" ? 2 : 0, z: view === "front" ? 2 : 0 },
      up: view === "top" ? { x: 0, y: 0, z: -1 } : homeCamera.up,
      projection: homeCamera.projection,
    };
    scale = initialScale;
    for (const apply of listeners) apply();
  }

  return { scene, connect, face };
}

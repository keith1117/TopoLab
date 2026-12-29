import { useEffect, useId, useRef, useState, type PointerEvent } from "react";

import { Icon } from "./Icon";
import type { Axis, TopologyProblem } from "./types";

type Point = [number, number];
type Vector = [number, number, number];
const axes: Axis[] = ["x", "y", "z"];
const views = {
  "3D view": [0.55, 0.34],
  "Front · XY": [0, 0],
  "Top · XZ": [0, Math.PI / 2],
  "Side · ZY": [Math.PI / 2, 0],
} satisfies Record<string, Point>;
const home: Point = views["3D view"];

export function ModelPreview({ problem }: { problem: TopologyProblem | null }) {
  const [angle, setAngle] = useState<Point>(home);
  const [zoom, setZoom] = useState(1);
  const drag = useRef<{ x: number; y: number; angle: Point } | null>(null);
  const camera = Object.entries(views).find(([, a]) => a === angle)?.[0] ?? "Custom";

  function rotate(event: PointerEvent<SVGSVGElement>) {
    const start = drag.current;
    if (!start || !event.currentTarget.hasPointerCapture(event.pointerId)) return;
    const azimuth = start.angle[0] - (event.clientX - start.x) * 0.009;
    const elevation = start.angle[1] + (event.clientY - start.y) * 0.009;
    setAngle([azimuth, Math.max(-1.56, Math.min(1.56, elevation))]);
  }

  const load = problem?.loads[0];
  const support = problem?.supports[0];
  if (!problem || !support || load?.kind !== "face") {
    return <div className="drawing-message"><Icon name="alert" size={26} />
      <strong>Check the problem inputs</strong>
      <span>Complete the setup to restore the preview.</span>
    </div>;
  }

  const mesh = problem.mesh;
  const count = mesh.element_counts.reduce((total, n) => total * n, 1);
  const force = `${load.total.toLocaleString("en-US", { maximumSignificantDigits: 8 })} N`;
  const gesture = {
    onPointerDown(event: PointerEvent<SVGSVGElement>) {
      if (event.button !== 0 || !event.isPrimary) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      drag.current = { angle, x: event.clientX, y: event.clientY };
    },
    onPointerMove: rotate,
    onLostPointerCapture() { drag.current = null; },
  };

  return (
    <>
      <div className="draft-canvas">
        <div className="camera-controls">
          <label>
            <Icon name="cube" size={16} />
            <select aria-label="Camera view" value={camera} onChange={(e) => {
              setAngle(views[e.target.value as keyof typeof views]);
              setZoom(1);
            }}>
              {Object.keys(views).map((view) => <option key={view}>{view}</option>)}
              {camera === "Custom" && <option disabled>Custom</option>}
            </select>
            <Icon name="chevron" size={14} />
          </label>
          <div className="camera-actions">
            <button type="button" title="Zoom out" aria-label="Zoom out" disabled={zoom <= 0.6}
              onClick={() => setZoom(Math.max(0.6, zoom - 0.2))}><Icon name="minus" /></button>
            <button type="button" title="Zoom in" aria-label="Zoom in" disabled={zoom >= 2}
              onClick={() => setZoom(Math.min(2, zoom + 0.2))}><Icon name="plus" /></button>
            <button type="button" title="Reset view" aria-label="Reset view"
              onClick={() => { setAngle(home); setZoom(1); }}><Icon name="fit" /></button>
          </div>
        </div>
        <Drawing
          problem={problem} angle={angle} zoom={zoom} gesture={gesture}
          label={`Mesh ${mesh.element_counts.join(" by ")}. Fixed ${support.axis} ${support.side}. ${force} along ${load.direction} on ${load.axis} ${load.side}.`}
        />
        <div className="legend">
          <span><i className="support-key" />Fixed face</span>
          <span><Icon name="load" size={16} />Applied load</span>
        </div>
        <span className="orbit-note">Drag to rotate</span>
      </div>
      <dl className="model-stats">
        <div><dt>{mesh.element_counts.some((n) => n > 80) ? "Mesh (simplified view)" : "Mesh"}</dt><dd>{mesh.element_counts.join(" × ")}</dd></div>
        <div><dt>Elements</dt><dd>{Number.isSafeInteger(count) ? count.toLocaleString("en-US") : "—"}</dd></div>
        <div><dt>Fixed face</dt><dd>{support.axis.toUpperCase()} {support.side}</dd></div>
        <div><dt>Load on {load.axis.toUpperCase()} {load.side}</dt>
          <dd>{force.replace("-", "−")} · {String(load.direction).toUpperCase()}</dd></div>
      </dl>
    </>
  );
}

// An orthographic drawing of the input domain. Only the three visible faces need
// grid lines. This preview never allocates the volume or evaluates the solver.
function Drawing({ problem, angle, zoom, gesture, label }: {
  problem: TopologyProblem;
  angle: Point;
  zoom: number;
  gesture: React.SVGProps<SVGSVGElement>;
  label: string;
}) {
  const uid = useId().replaceAll(":", "");
  const svg = useRef<SVGSVGElement>(null);
  const [[width, height], setSize] = useState<Point>([840, 420]);
  useEffect(() => {
    const target = svg.current;
    if (!target || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([{ contentRect }]) => {
      if (contentRect.width && contentRect.height) setSize([contentRect.width, contentRect.height]);
    });
    observer.observe(target);
    return () => observer.disconnect();
  }, []);
  const [yaw, pitch] = angle;
  const sx = Math.sin(yaw), cx = Math.cos(yaw), sy = Math.sin(pitch), cy = Math.cos(pitch);
  const basis: Point[] = [[cx, sx * sy], [0, -cy], [-sx, cx * sy]];
  const normal = [sx * cy, sy, cx * cy];
  const lengths = problem.mesh.lengths;
  const normalized = lengths.map((n) => n / Math.max(...lengths));
  const extent = (d: number) => basis.reduce((sum, p, i) => sum + Math.abs(p[d]) * normalized[i], 0);
  const small = width < 520;
  const pad = small ? 104 : 125;
  const scale = Math.min((width - (small ? 58 : 104)) / extent(0), (height - pad) / extent(1), width * 4) * zoom;
  const center: Point = [width / 2, height / 2 + (small ? 8 : 0)];
  const project = (v: Vector): Point => {
    const result: Point = [...center];
    for (let i = 0; i < 3; i++) {
      const distance = v[i] * normalized[i] * scale;
      result[0] += basis[i][0] * distance;
      result[1] += basis[i][1] * distance;
    }
    return result;
  };
  function face(index: number, sign: number) {
    const i = (index + 1) % 3, j = (index + 2) % 3;
    const at = (u: number, v: number) => {
      const point: Vector = [0, 0, 0];
      point[index] = sign * 0.5;
      point[i] = u - 0.5;
      point[j] = v - 0.5;
      return project(point);
    };
    const corners = [[0, 0], [1, 0], [1, 1], [0, 1]].map(([u, v]) => at(u, v).join(",")).join(" ");
    const grid = [i, j].map((axis) => {
      const count = problem.mesh.element_counts[axis];
      const stride = Math.ceil(count / 80);
      let path = "";
      for (let n = stride; n < count; n += stride) {
        const t = n / count;
        path += i === axis ? `M${at(t, 0)}L${at(t, 1)}` : `M${at(0, t)}L${at(1, t)}`;
      }
      return path;
    }).join("");
    return { corners, grid };
  }

  const support = problem.supports[0];
  const plate = face(axes.indexOf(support.axis), support.side === "min" ? -1 : 1);
  const load = problem.loads[0];
  if (load.kind !== "face") return null;
  const loadAxis = axes.indexOf(load.axis);
  const direction = typeof load.direction === "number" ? load.direction : axes.indexOf(load.direction);
  const transverse = [0, 1, 2].filter((i) => i !== loadAxis && i !== direction)
    .sort((a, b) => normalized[b] - normalized[a])[0];
  const sign = Math.sign(load.total);
  const [dx, dy] = basis[direction].map((v) => v * sign);
  const size = small ? 0.71 : 1;
  const edge = project([-0.5, -0.5, 0.5]);
  const end = project([0.5, -0.5, 0.5]);
  return (
    <svg className="model-drawing" ref={svg} {...gesture} role="img"
      aria-label={label} viewBox={`0 0 ${width} ${height}`}>
      <defs>
        <pattern id={`plate-${uid}`} width="7" height="7" patternUnits="userSpaceOnUse"
          patternTransform="rotate(35)">
          <rect width="7" height="7" fill="#3479f6" fillOpacity=".26" />
          <path d="M0 0V7" stroke="#115bd9" strokeWidth="2.6" opacity=".88" />
        </pattern>
        {["#8cb7ec", "#d7eaff", "#afcff5"].map((color, i) => (
          <linearGradient id={`side${i}-${uid}`} x2=".4" y2="1" key={color}>
            <stop stopColor={["#aecff4", "#f1f8ff", "#d4e7fd"][i]} />
            <stop offset="1" stopColor={color} />
          </linearGradient>
        ))}
      </defs>
      <g strokeLinejoin="round">
        {normal.map((n, i) => {
          if (Math.abs(n) < 1e-7) return null;
          const plane = face(i, Math.sign(n));
          return <g key={i}>
            <polygon points={plane.corners} fill={`url(#side${i}-${uid})`} stroke="#315c98" strokeWidth="1.4" />
            <path d={plane.grid} stroke="#4777ae" strokeOpacity=".85" strokeWidth=".95" />
          </g>;
        })}
        <polygon points={plate.corners} fill={`url(#plate-${uid})`} stroke="#155bd7" strokeWidth="2.3" />
      </g>
      {[-0.34, 0, 0.34].map((offset) => {
        const pt: Vector = [0, 0, 0];
        pt[loadAxis] = load.side === "min" ? -0.5 : 0.5;
        pt[transverse] = offset;
        if (loadAxis !== direction) pt[direction] = -sign * 0.32;
        const [x, y] = project(pt);
        return <g key={offset} transform={`translate(${x} ${y}) scale(${size})`}>
          {Math.hypot(dx, dy) < 0.05 ? (
            <g fill="#fff" stroke="#dc5918" strokeWidth="2">
              <circle r="6" />
              {normal[direction] * sign > 0 ? <circle r="1.2" /> : <path d="M-3 -3L3 3M3 -3L-3 3" />}
            </g>
          ) : (
            <g transform={`rotate(${Math.atan2(dy, dx) * 180 / Math.PI})`}>
              <path d="M-62 0H-10" stroke="#fff" strokeWidth="6" strokeLinecap="round" />
              <path d="M-62 0H-10" stroke="#ed5917" strokeWidth="3.6" strokeLinecap="round" />
              <path d="M1 0L-13 -6V6Z" fill="#ed5917" />
            </g>
          )}
        </g>;
      })}
      {!small && angle === home && zoom <= 1 && normalized[0] * scale > 85 && (
        <g className="dimension">
          <path d={`M${edge[0]} ${edge[1]+6}v25M${end[0]} ${end[1]+6}v25M${edge[0]} ${edge[1]+23}L${end[0]} ${end[1]+23}`} />
          <circle cx={edge[0]} cy={edge[1]+23} r="2" />
          <circle cx={end[0]} cy={end[1]+23} r="2" />
          <text x={(edge[0]+end[0])/2} y={(edge[1]+end[1])/2+27}>{lengths[0]} m</text>
        </g>
      )}
      <g transform={`translate(${small ? 36 : 50} ${height-(small ? 38 : 48)}) scale(${size})`}>
        {basis.map(([x, y], i) => (
          <g key={i} color={["#d65442", "#188368", "#2562cc"][i]}>
            <path d={`M0 0L${x*25} ${y*25}`} stroke="currentColor" strokeWidth="2" />
            <text x={x*36} y={y*36+4} textAnchor="middle" fill="currentColor" fontSize="12" fontWeight="600">
              {axes[i].toUpperCase()}
            </text>
          </g>
        ))}
      </g>
    </svg>
  );
}

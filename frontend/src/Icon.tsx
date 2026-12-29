const paths = {
  swap: "M3 7h18m-4-4 4 4-4 4m4 6H3m4-4-4 4 4 4",
  compare: "M3 4h7v16H3zM14 4h7v16h-7z",
  setup: "M3 7h5m4 0h9M3 17h9m4 0h5M12 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm4 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z",
  reset: "M3 10a9 9 0 1 1 2 8M3 4v6h6",
  cube: "m12 2 9 5v10l-9 5-9-5V7l9-5Zm-9 5 9 5 9-5m-9 5v10",
  grid: "M4 4h16v16H4zM4 9.33h16M4 14.67h16M9.33 4v16M14.67 4v16",
  history: "M3 10a9 9 0 1 1 2 8M3 4v6h6m3-3v5l3 2",
  chevron: "m6 9 6 6 6-6",
  layers: "m12 3 10 5-10 5L2 8l10-5Zm-10 9 10 5 10-5M2 16l10 5 10-5",
  load: "M12 3v13m-5-5 5 5 5-5M3 20h18",
  settings: "M3 3v18h18M6 16l5-6 4 2 5-8",
  play: "M6 4.5v15L19 12 6 4.5Z",
  refresh: "M20 10a8.2 8.2 0 0 0-14-4L3 9m0-6v6h6m-5 5a8.2 8.2 0 0 0 14 4l3-3m0 6v-6h-6",
  guide: "M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1Zm0 0v14",
  close: "M6 6l12 12M6 18 18 6",
  plus: "M5 12h14M12 5v14",
  minus: "M5 12h14",
  fit: "M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  chart: "M4 19V5m0 14h16M7 14l4-5 4 2 5-7",
  alert: "M12 3 2 20h20L12 3Zm0 6v5m0 3v.05",
  stop: "M5 5h14v14H5Z",
};

export function Icon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return (
    <svg
      aria-hidden="true" width={size} height={size} viewBox="0 0 24 24"
      fill={name === "play" || name === "stop" ? "currentColor" : "none"}
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}

import type { ReactElement } from 'react';

/** Line icons for the toolbar and feature list (24-unit grid, stroke = currentColor). */
const PATHS: Record<string, ReactElement> = {
  undo: <path d="M9 7 4 12l5 5M4 12h11a5 5 0 0 1 0 10h-3" />,
  redo: <path d="m15 7 5 5-5 5m5-5H9a5 5 0 0 0 0 10h3" />,
  hull: <path d="M2 9h20l-3 7c-1 2-2 3-4 3H8c-2 0-3-1-4-3L2 9Z" />,
  grid: <path d="M4 4v16M9 4v16M14 4v16M19 4v16M2 8h20M2 15h20" strokeWidth={1.4} />,
  generate: (
    <>
      <path d="M3 18 12 4l9 14H3Z" />
      <path d="m12 9 1.2 2.8 2.8 1.2-2.8 1.2L12 17l-1.2-2.8L8 13l2.8-1.2L12 9Z" />
    </>
  ),
  plate: <path d="M4 7 14 3l6 4v10l-10 4-6-4V7Zm0 0 6 4 10-4M10 11v10" />,
  stiffener: (
    <>
      <path d="M3 19h18" />
      <path d="M8 19V8h3" />
      <path d="M16 19V8h3" />
    </>
  ),
  section: (
    <>
      <path d="M12 2v20" strokeDasharray="2 2" />
      <path d="M3 9h9v10H5a2 2 0 0 1-2-2V9Z" />
      <path d="M12 9h9" opacity={0.4} />
    </>
  ),
  fit: <path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5M9 9h6v6H9z" />,
  edit: <path d="m4 20 1-5L16 4l4 4L9 19l-5 1ZM14 6l4 4" />,
  delete: <path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13" />,
  restore: <path d="M4 12a8 8 0 1 0 3-6.2M4 4v5h5" />,
  feature: <circle cx={12} cy={12} r={3} />,
  history: <path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2" />,
  parts: <path d="M4 4h16v16H4zM4 10h16M10 10v10" />,
  eye: (
    <>
      <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z" />
      <circle cx={12} cy={12} r={3} />
    </>
  ),
  eyeOff: (
    <>
      <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z" opacity={0.35} />
      <path d="M4 4l16 16" />
    </>
  ),
  open: <path d="M4 6h6l2 2h8v11H4V6Z" />,
  structure: <path d="M3 20h18M5 20V9l7-5 7 5v11M9 20v-7h6v7M5 13h14" />,
  check: <path d="m5 12 5 5 9-10" />,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  similar: <path d="M3 6h5v5H3zM10 6h5v5h-5zM17 6h4v5h-4zM3 15h18" />,
  ring: <path d="M6 20V9a6 6 0 0 1 12 0v11M4 20h16" />,
  copy: <path d="M8 8h12v12H8zM4 16V4h12" />,
  isolate: <path d="M12 4v4M12 16v4M4 12h4M16 12h4M9 9h6v6H9z" />,
  ai: <path d="m12 3 2 6 6 2-6 2-2 6-2-6-6-2 6-2 2-6Z" />,
  select: <path d="M5 3l14 7-6 2-2 6L5 3Z" />,
  move: (
    <path d="M12 3v18M3 12h18M12 3l-3 3m3-3 3 3M12 21l-3-3m3 3 3-3M3 12l3-3m-3 3 3 3M21 12l-3-3m3 3-3 3" />
  ),
  mirror: <path d="M12 3v18M9 7 4 17h5V7ZM15 7l5 10h-5V7Z" />,
  sketch: <path d="M4 20h4L19 9l-4-4L4 16v4ZM13 7l4 4M3 3h6M3 3v6" />,
  bulkhead: <path d="M5 4h14v16H5zM5 9h14M5 14h14" />,
  longBulkhead: <path d="M3 7h18v10H3zM8 7v10M13 7v10M18 7v10" />,
  platform: <path d="M3 10l9-5 9 5-9 5-9-5ZM3 14l9 5 9-5" />,
  frame: <path d="M6 20V10a6 6 0 0 1 12 0v10" />,
  longitudinal: <path d="M3 8h18M3 16h18M7 8v8" />,
  sun: (
    <path d="M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  ),
  moon: <path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z" />,
  rect: <path d="M4 6h16v12H4z" />,
  circle: <circle cx={12} cy={12} r={8} />,
  detail: <path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 8v4l3 2" />,
};

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.7}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {PATHS[name]}
    </svg>
  );
}

// One small icon set for the whole app (no icon library). Simple outline icons, 24x24, stroke = currentColor.
// MAJED icons (taken from Dalila, map icons removed).
import type { SVGProps } from "react";

export const ICONS = {
  map: "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2Zm0 0v14m6-12v14",
  chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z",
  send: "M5 12h13M12 5l7 7-7 7",
  refresh: "M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4",
  pin: "M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Zm0-9a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm9 2-3.5-3.5",
  factory: "M3 21V10l5 3v-3l5 3v-3l5 3V4h3v17H3Zm4-4h2m4 0h2",
  tag: "M3 12V4h8l10 10-8 8L3 12Zm4.5-4.5h.01",
  grid: "M4 4h16v16H4V4Zm0 8h16M12 4v16",
  check: "M5 12.5 10 17 19 7",
  x: "M6 6l12 12M18 6 6 18",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 9a7 7 0 0 1 14 0",
  logout: "M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4M9 8l-4 4 4 4M5 12h10",
  history: "M4 12a8 8 0 1 0 2.3-5.6M4 4v3.5h3.5M12 8v4l3 2",
  plus: "M12 5v14M5 12h14",
  compass: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm3.5-12.5-2 5-5 2 2-5 5-2Z",
  sort: "M7 4v16M3 16l4 4 4-4M17 20V4M13 8l4-4 4 4",
  speakerOff: "M4 9h3l5-4v14l-5-4H4V9Zm12 1 5 5m0-5-5 5",
  stop: "M7 7h10v10H7V7Z",
  mic: "M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3Zm-7 9a7 7 0 0 0 14 0M12 19v3",
  // MAJED
  bell: "M6 16V11a6 6 0 1 1 12 0v5l2 2H4l2-2Zm4 4h4",
  file: "M7 3h7l5 5v13H7V3Zm7 0v5h5M10 13h6m-6 4h6",
  clipboard: "M9 4h6v3H9V4ZM7 5H5v16h14V5h-2M9 12l2 2 4-4",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-6 10a6 6 0 0 1 12 0m2-10a3 3 0 1 0 0-6m2 16a5 5 0 0 0-3-4.6",
  scale: "M12 3v18M7 21h10M5 7h14M5 7l-3 7a3 3 0 0 0 6 0L5 7Zm14 0-3 7a3 3 0 0 0 6 0l-3-7Z",
  dashboard: "M4 4h7v9H4V4Zm9 0h7v5h-7V4ZM4 15h7v5H4v-5Zm9-4h7v9h-7v-9Z",
  alert: "M12 3 2 20h20L12 3Zm0 7v4m0 3h.01",
  calendar: "M4 6h16v15H4V6Zm0 5h16M8 3v4m8-4v4",
  folder: "M3 6h6l2 2h10v12H3V6Z",
  upload: "M12 16V4m-5 5 5-5 5 5M4 20h16",
  sparkle: "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2 2-6Z",
} as const;

export type IconName = keyof typeof ICONS;

type P = Omit<SVGProps<SVGSVGElement>, "name"> & { name: IconName; size?: number };

export function Icon({ name, size = 18, strokeWidth = 1.9, ...rest }: P) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      {...rest}
    >
      <path d={ICONS[name]} />
    </svg>
  );
}

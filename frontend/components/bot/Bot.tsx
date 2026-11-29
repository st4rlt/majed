"use client";
// Client-only wrapper (three.js needs the browser) + speech bubble.
import dynamic from "next/dynamic";
import type { BotProps } from "./MajedBot3D";
import { cn } from "@/lib/cn";

const MajedBot3D = dynamic(() => import("./MajedBot3D"), {
  ssr: false,
  loading: () => <div className="h-full w-full animate-pulse rounded-full bg-brand-50" />,
});

export default function Bot({
  bubble,
  bubbleSide = "top",
  ...props
}: BotProps & { bubble?: string | null; bubbleSide?: "top" | "start" }) {
  const size = props.size ?? 160;
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <MajedBot3D {...props} />
      {bubble && (
        <div
          role="status"
          aria-live="polite"
          className={cn(
            "dz-panel-in pointer-events-none absolute z-10 w-max max-w-[220px] rounded-lg border border-line bg-surface px-3 py-2 text-xs text-ink shadow-[var(--shadow-pop)]",
            bubbleSide === "top" ? "bottom-full end-2 mb-1" : "end-full top-4 me-2",
          )}
        >
          {bubble}
        </div>
      )}
    </div>
  );
}

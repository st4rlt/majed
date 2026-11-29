"use client";
// The bot in the bottom corner of every page. Click: opens the MAJED chat drawer.
// "Follow" mode: it glides after the mouse (spring), stays a little away from the cursor and never
// blocks clicks (pointer-events: none). Esc or the toggle button sends it back to its corner.
import { useEffect, useRef } from "react";
import Bot from "./Bot";
import { Icon } from "@/components/ui/Icons";
import { restoreBotPrefs, useBot } from "@/lib/botStore";
import { useTx } from "@/lib/labels";
import { cn } from "@/lib/cn";

const SIZE = 120;
const MARGIN = 16;

export default function FloatingBot() {
  const tx = useTx();
  const { mood, bubble, follow, setFollow, chatOpen, setChatOpen, say } = useBot();
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => restoreBotPrefs(), []);

  // follow the mouse with a spring; back to the corner when follow is off
  useEffect(() => {
    const box = boxRef.current;
    if (!box) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const rtl = () => document.documentElement.dir === "rtl";
    const home = () => ({
      x: rtl() ? MARGIN : window.innerWidth - SIZE - MARGIN,
      y: window.innerHeight - SIZE - MARGIN,
    });
    const pos = home();
    const vel = { x: 0, y: 0 };
    let target = home();
    let raf = 0;
    let last = performance.now();

    const onMove = (e: PointerEvent) => {
      if (!useBot.getState().follow) return;
      // sit below-right of the cursor (flip near the edges) so it never hides what is pointed at
      const flipX = e.clientX + SIZE + 40 > window.innerWidth;
      const flipY = e.clientY + SIZE + 40 > window.innerHeight;
      target = {
        x: flipX ? e.clientX - SIZE - 24 : e.clientX + 24,
        y: flipY ? e.clientY - SIZE - 16 : e.clientY + 16,
      };
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && useBot.getState().follow) setFollow(false);
    };
    const onResize = () => {
      if (!useBot.getState().follow) target = home();
    };

    const tick = (now: number) => {
      raf = requestAnimationFrame(tick);
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      if (!useBot.getState().follow) target = home();
      if (reduced) {
        pos.x = target.x;
        pos.y = target.y;
      } else {
        // critically damped-ish spring: playful but not bouncy
        const k = 38;
        const d = 11;
        vel.x += ((target.x - pos.x) * k - vel.x * d) * dt;
        vel.y += ((target.y - pos.y) * k - vel.y * d) * dt;
        pos.x += vel.x * dt;
        pos.y += vel.y * dt;
      }
      pos.x = Math.min(window.innerWidth - SIZE, Math.max(0, pos.x));
      pos.y = Math.min(window.innerHeight - SIZE, Math.max(0, pos.y));
      box.style.transform = `translate3d(${pos.x}px, ${pos.y}px, 0)`;
    };
    raf = requestAnimationFrame(tick);
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", onResize);
    };
  }, [setFollow]);

  return (
    <>
      <div
        ref={boxRef}
        className={cn("fixed left-0 top-0 z-40", follow && "pointer-events-none")}
        style={{ width: SIZE, height: SIZE, willChange: "transform" }}
      >
        <Bot
          mood={mood}
          size={SIZE}
          bubble={bubble}
          title={tx("MAJED — ouvrir le chat", "ماجد — فتح المحادثة")}
          onClick={() => {
            if (follow) return;
            setChatOpen(!chatOpen);
            if (!chatOpen) say(tx("Bonjour ! Posez-moi une question sur les marchés.", "مرحبا! اسألني عن الصفقات."));
          }}
        />
      </div>
      <button
        type="button"
        onClick={() => {
          setFollow(!follow);
          say(follow ? tx("Je retourne à ma place.", "أرجع إلى مكاني.") : tx("Je vous suis ! (Échap pour arrêter)", "أتبعك! (Esc للإيقاف)"));
        }}
        aria-pressed={follow}
        title={tx("Le robot suit la souris", "الروبوت يتبع الفأرة")}
        className={cn(
          "fixed bottom-3 z-50 flex items-center gap-1 rounded-full border border-line px-2.5 py-1 text-[11px] font-medium shadow-[var(--shadow-panel)]",
          "end-[148px]",
          follow ? "bg-brand-700 text-white" : "bg-surface text-ink-muted hover:bg-subtle",
        )}
      >
        <Icon name="compass" size={13} />
        {follow ? tx("Me suit", "يتبعني") : tx("Suivre la souris", "اتبع الفأرة")}
      </button>
    </>
  );
}

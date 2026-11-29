"use client";
// Side drawer with the MAJED chat, opened by clicking the floating bot.
import Link from "next/link";
import ChatPanel from "./ChatPanel";
import { Icon } from "@/components/ui/Icons";
import { useBot } from "@/lib/botStore";
import { useTx } from "@/lib/labels";

export default function ChatDrawer() {
  const tx = useTx();
  const { chatOpen, setChatOpen } = useBot();
  if (!chatOpen) return null;
  return (
    <aside
      className="dz-panel-in dz-glass-light fixed bottom-36 end-4 z-40 flex h-[min(560px,calc(100vh-11rem))] w-[min(400px,calc(100vw-2rem))] flex-col overflow-hidden rounded-xl"
      aria-label={tx("Chat MAJED", "محادثة ماجد")}
    >
      <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
        <Icon name="chat" />
        <p className="text-sm font-semibold">{tx("Chat MAJED", "محادثة ماجد")}</p>
        <Link href="/chat" className="ms-auto text-xs text-brand-700 hover:underline" onClick={() => setChatOpen(false)}>
          {tx("Plein écran", "ملء الشاشة")}
        </Link>
        <button
          type="button"
          onClick={() => setChatOpen(false)}
          className="rounded p-1 text-ink-muted hover:bg-subtle"
          aria-label={tx("Fermer", "إغلاق")}
        >
          <Icon name="x" size={16} />
        </button>
      </div>
      <div className="min-h-0 flex-1">
        <ChatPanel compact />
      </div>
    </aside>
  );
}

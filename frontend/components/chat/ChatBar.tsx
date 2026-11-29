"use client";
// Chat bar fixed at the bottom of the dashboard. The conversation opens above the bar after a question
// (collapsible); the robot in the middle of the hub reacts to it (shared bot store).
import Link from "next/link";
import { useState } from "react";
import { ChatComposer, ChatMessages, useSuggestions } from "./ChatPanel";
import { Icon } from "@/components/ui/Icons";
import { useChat } from "@/lib/chatStore";
import { useTx } from "@/lib/labels";
import { cn } from "@/lib/cn";

export default function ChatBar() {
  const tx = useTx();
  const { messages, send, busy } = useChat();
  const suggestions = useSuggestions();
  const [open, setOpen] = useState(messages.length > 0);
  const show = open && messages.length > 0;

  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-30 md:start-56">
      <div className="pointer-events-auto mx-auto w-full max-w-3xl px-3 pb-3">
        <div className="dz-glass-light overflow-hidden rounded-2xl">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => setOpen(!open)}
              aria-expanded={show}
              className="flex w-full items-center gap-2 border-b border-line px-4 py-2 text-xs font-medium text-ink-muted hover:bg-subtle"
            >
              <Icon name="chat" size={14} />
              {tx(`Conversation (${messages.length})`, `المحادثة (${messages.length})`)}
              <Link href="/chat" onClick={(e) => e.stopPropagation()} className="ms-auto text-brand-700 hover:underline">
                {tx("Plein écran", "ملء الشاشة")}
              </Link>
              <span className={cn("transition", show ? "rotate-180" : "")} aria-hidden>
                ▾
              </span>
            </button>
          )}
          {show && <ChatMessages intro={false} compact className="max-h-[45vh]" />}
          {messages.length === 0 && (
            <div className="dz-scroll flex gap-2 overflow-x-auto px-3 pt-3">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setOpen(true);
                    void send(q);
                  }}
                  className="shrink-0 rounded-full border border-line bg-surface px-3 py-1 text-xs text-ink-muted hover:border-brand-500 hover:text-brand-700"
                >
                  {q}
                </button>
              ))}
            </div>
          )}
          <ChatComposer rows={1} className="p-3" onSend={() => setOpen(true)} inputId="majed-chat-input" />
        </div>
      </div>
    </div>
  );
}

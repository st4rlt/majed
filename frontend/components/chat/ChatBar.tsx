"use client";
// Chat bar at the bottom of the dashboard (the robot in the hub reacts to it through the bot store).
// - one rounded bar: MAJED avatar + status, a text box that grows with the text (1 to 5 lines), send / stop
// - suggestions: shown before the first question, and any time with the lightbulb button
// - the conversation opens above the bar after a question: minimise, new conversation, full screen
// - keys: Enter sends, Shift+Enter new line, "/" focuses the bar, Esc minimises the conversation
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ChatMessages, useSuggestions } from "./ChatPanel";
import { Icon } from "@/components/ui/Icons";
import { useBot } from "@/lib/botStore";
import { useChat } from "@/lib/chatStore";
import { MAX_MESSAGE_CHARS } from "@/lib/config";
import { useTx } from "@/lib/labels";
import { cn } from "@/lib/cn";

const MAX_LINES_PX = 120;

export default function ChatBar() {
  const tx = useTx();
  const { messages, send, busy, stop, clear } = useChat();
  const setMood = useBot((s) => s.setMood);
  const suggestions = useSuggestions();
  const [text, setText] = useState("");
  const [open, setOpen] = useState(messages.length > 0);
  const [showIdeas, setShowIdeas] = useState(false);
  const [focused, setFocused] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const streaming = messages.at(-1)?.state === "streaming";

  // grow the text box with its content
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_LINES_PX)}px`;
  }, [text]);

  // "/" focuses the bar, Esc minimises the conversation
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (e.target as HTMLElement | null)?.isContentEditable;
      if (e.key === "/" && !typing) {
        e.preventDefault();
        inputRef.current?.focus();
      } else if (e.key === "Escape") {
        setOpen(false);
        setShowIdeas(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const ask = (q: string) => {
    if (!q.trim() || busy) return;
    void send(q);
    setText("");
    setOpen(true);
    setShowIdeas(false);
  };

  const ideasVisible = showIdeas || (messages.length === 0 && focused && !text);
  const status = streaming
    ? tx("MAJED répond…", "ماجد يجيب…")
    : busy
      ? tx("MAJED cherche…", "ماجد يبحث…")
      : tx("Prêt — décret 2014-1039 et données AFI", "جاهز — الأمر 1039 ومعطيات الوكالة");

  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-30">
      <div className="pointer-events-auto mx-auto w-full max-w-3xl px-3 pb-3">
        {/* conversation */}
        {open && messages.length > 0 && (
          <div className="dz-panel-in dz-glass-light mb-2 overflow-hidden rounded-2xl">
            <div className="flex items-center gap-2 border-b border-line px-4 py-2">
              <Avatar busy={busy} />
              <div className="min-w-0 flex-1 leading-tight">
                <p className="text-sm font-semibold">MAJED</p>
                <p className="truncate text-[11px] text-ink-muted">{status}</p>
              </div>
              <HeaderButton label={tx("Nouvelle conversation", "محادثة جديدة")} onClick={() => { clear(); setOpen(false); }} icon="refresh" />
              <Link href="/chat" title={tx("Plein écran", "ملء الشاشة")} aria-label={tx("Plein écran", "ملء الشاشة")} className="rounded-md p-1.5 text-ink-muted hover:bg-subtle hover:text-ink">
                <Icon name="grid" size={16} />
              </Link>
              <HeaderButton label={tx("Réduire (Échap)", "تصغير (Esc)")} onClick={() => setOpen(false)} icon="x" />
            </div>
            <ChatMessages intro={false} compact className="max-h-[45vh]" />
          </div>
        )}

        {/* suggestions */}
        {ideasVisible && (
          <div className="dz-panel-in mb-2 flex flex-wrap justify-center gap-2" onMouseDown={(e) => e.preventDefault()}>
            {suggestions.map((q) => (
              <button
                key={q}
                type="button"
                disabled={busy}
                onClick={() => ask(q)}
                className="rounded-full border border-line bg-surface px-3 py-1.5 text-xs text-ink shadow-[var(--shadow-panel)] hover:border-brand-500 hover:text-brand-700 disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>
        )}

        {/* the bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(text);
          }}
          className={cn(
            "dz-glass-light flex items-end gap-2 rounded-[28px] p-2 transition",
            focused && "ring-2 ring-brand-600/25",
          )}
        >
          <button
            type="button"
            onClick={() => (messages.length ? setOpen(!open) : inputRef.current?.focus())}
            className="shrink-0"
            title={messages.length ? tx("Afficher / masquer la conversation", "إظهار / إخفاء المحادثة") : "MAJED"}
            aria-label={tx("Conversation", "المحادثة")}
          >
            <Avatar busy={busy} count={!open ? messages.filter((m) => m.role === "assistant").length : 0} />
          </button>
          <textarea
            id="majed-chat-input"
            ref={inputRef}
            dir="auto"
            rows={1}
            value={text}
            maxLength={MAX_MESSAGE_CHARS}
            placeholder={tx("Demandez à MAJED… (appuyez sur / pour écrire)", "اسأل ماجد… (اضغط / للكتابة)")}
            aria-label={tx("Question pour MAJED", "سؤال لماجد")}
            onFocus={() => setFocused(true)}
            onBlur={() => {
              setFocused(false);
              if (!busy) setMood("idle");
            }}
            onChange={(e) => {
              setText(e.target.value);
              if (!busy) setMood(e.target.value ? "listening" : "idle");
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                ask(text);
              }
            }}
            className="dz-scroll max-h-[120px] min-h-10 flex-1 resize-none bg-transparent px-1 py-2.5 text-[15px] leading-5 text-ink placeholder:text-ink-faint focus:outline-none"
          />
          {text.length > MAX_MESSAGE_CHARS - 100 && (
            <span className="self-center text-[11px] text-ink-faint">{MAX_MESSAGE_CHARS - text.length}</span>
          )}
          <button
            type="button"
            onClick={() => setShowIdeas(!showIdeas)}
            aria-pressed={showIdeas}
            title={tx("Idées de questions", "أفكار أسئلة")}
            aria-label={tx("Idées de questions", "أفكار أسئلة")}
            className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-full", showIdeas ? "bg-brand-50 text-brand-700" : "text-ink-muted hover:bg-subtle")}
          >
            <Icon name="sparkle" size={18} />
          </button>
          {busy ? (
            <button
              type="button"
              onClick={stop}
              title={tx("Arrêter", "إيقاف")}
              aria-label={tx("Arrêter", "إيقاف")}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ink text-white hover:opacity-90"
            >
              <Icon name="stop" size={16} />
            </button>
          ) : (
            <button
              type="submit"
              disabled={!text.trim()}
              title={tx("Envoyer (Entrée)", "إرسال (Enter)")}
              aria-label={tx("Envoyer", "إرسال")}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-700 text-white transition hover:bg-brand-800 disabled:bg-subtle disabled:text-ink-faint"
            >
              <Icon name="send" size={18} className="rtl:rotate-180" />
            </button>
          )}
        </form>
        <p className="mt-1 text-center text-[11px] text-ink-faint">
          {focused
            ? tx("Entrée pour envoyer · Maj+Entrée pour aller à la ligne", "Enter للإرسال · Shift+Enter لسطر جديد")
            : tx("MAJED informe, il ne valide rien : vérifiez les sources citées.", "ماجد يُعلم ولا يصادق: تثبت من المصادر.")}
        </p>
      </div>
    </div>
  );
}

function Avatar({ busy, count = 0 }: { busy: boolean; count?: number }) {
  return (
    <span className="relative flex h-10 w-10 items-center justify-center rounded-full bg-brand-700 text-white">
      <Icon name="sparkle" size={18} />
      <span
        className={cn(
          "absolute bottom-0 end-0 h-3 w-3 rounded-full border-2 border-surface",
          busy ? "animate-pulse bg-sun" : "bg-success",
        )}
        aria-hidden
      />
      {count > 0 && (
        <span className="absolute -top-1 -end-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-danger px-1 text-[10px] font-bold">
          {count}
        </span>
      )}
    </span>
  );
}

function HeaderButton({ label, onClick, icon }: { label: string; onClick: () => void; icon: "x" | "refresh" }) {
  return (
    <button type="button" onClick={onClick} title={label} aria-label={label} className="rounded-md p-1.5 text-ink-muted hover:bg-subtle hover:text-ink">
      <Icon name={icon} size={16} />
    </button>
  );
}

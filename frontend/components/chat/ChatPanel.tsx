"use client";
// MAJED chat (from Dalila's ChatPanel, simplified): messages with label badges and source chips, composer.
// Answers are rendered as Markdown without raw HTML. Labels and sources come from the server, never guessed.
import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkBreaks from "remark-breaks";
import remarkGfm from "remark-gfm";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icons";
import { Textarea } from "@/components/ui/Input";
import { useBot } from "@/lib/botStore";
import { useChat, type ChatMsg } from "@/lib/chatStore";
import { MAX_MESSAGE_CHARS } from "@/lib/config";
import { useT } from "@/lib/i18n";
import { answerTone, useTx } from "@/lib/labels";
import { cn } from "@/lib/cn";

const SUGGESTIONS: [string, string][] = [
  ["Quels appels d'offres sont en retard ?", "ما هي طلبات العروض المتأخرة؟"],
  ["Un marché de travaux de 450 000 DT TTC peut-il passer en procédure simplifiée ?", "صفقة أشغال بـ 450 ألف دينار: هل تمر بالإجراءات المبسطة؟"],
  ["Le délai de 15 jours pour l'évaluation est-il légal ?", "هل أجل 15 يوما للتقييم قانوني؟"],
  ["Quelles déclarations attendent l'approbation ?", "ما هي التصاريح التي تنتظر المصادقة؟"],
];

export default function ChatPanel({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <ChatMessages compact={compact} className="flex-1" />
      <ChatComposer className="border-t border-line bg-surface p-3" />
    </div>
  );
}

/** Message list (with suggestions while empty). Scrolls to the last message. */
export function ChatMessages({ compact = false, intro = true, className }: { compact?: boolean; intro?: boolean; className?: string }) {
  const tx = useTx();
  const { messages, send } = useChat();
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  return (
    <div ref={listRef} className={cn("dz-scroll min-h-0 space-y-3 overflow-y-auto p-4", className)} aria-live="polite">
      {messages.length === 0 && intro && (
        <div className="space-y-3">
          <p className="text-sm text-ink-muted">
            {tx(
              "Je réponds à partir du tableau de suivi AFI, des données saisies dans MAJED et du décret 2014-1039. Je ne valide, ne signe et ne publie rien.",
              "أجيب انطلاقا من جدول المتابعة ومعطيات ماجد والأمر عدد 1039 لسنة 2014. لا أصادق ولا أمضي ولا أنشر أي شيء.",
            )}
          </p>
          <div className={cn("grid gap-2", !compact && "sm:grid-cols-2")}>
            {SUGGESTIONS.map(([fr, ar]) => (
              <button
                key={fr}
                type="button"
                onClick={() => void send(tx(fr, ar))}
                className="rounded-md border border-line bg-surface px-3 py-2 text-start text-sm text-ink hover:border-brand-500 hover:bg-brand-50"
              >
                {tx(fr, ar)}
              </button>
            ))}
          </div>
        </div>
      )}
      {messages.map((m) => (
        <Message key={m.id} m={m} />
      ))}
    </div>
  );
}

export function useSuggestions(): string[] {
  const tx = useTx();
  return SUGGESTIONS.map(([fr, ar]) => tx(fr, ar));
}

/** Text box + send / stop. Enter sends, Shift+Enter = new line. The bot listens while the user types. */
export function ChatComposer({ className, onSend, rows = 2, autoFocus, inputId }: { className?: string; onSend?: () => void; rows?: number; autoFocus?: boolean; inputId?: string }) {
  const tx = useTx();
  const { messages, busy, send, stop, clear } = useChat();
  const setMood = useBot((s) => s.setMood);
  const [text, setText] = useState("");

  const submit = () => {
    if (!text.trim() || busy) return;
    void send(text);
    setText("");
    onSend?.();
  };

  return (
    <form
      className={className}
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <div className="flex items-end gap-2">
        <Textarea
          id={inputId}
          rows={rows}
          value={text}
          autoFocus={autoFocus}
          maxLength={MAX_MESSAGE_CHARS}
          placeholder={tx("Posez votre question à MAJED (fr, ar, tounsi)…", "اكتب سؤالك لماجد…")}
          aria-label={tx("Message", "الرسالة")}
          onChange={(e) => {
            setText(e.target.value);
            if (!busy) setMood(e.target.value ? "listening" : "idle");
          }}
          onBlur={() => !busy && setMood("idle")}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
        />
        {busy ? (
          <Button variant="secondary" size="icon" onClick={stop} aria-label={tx("Arrêter", "إيقاف")}>
            <Icon name="stop" />
          </Button>
        ) : (
          <Button type="submit" size="icon" disabled={!text.trim()} aria-label={tx("Envoyer", "إرسال")}>
            <Icon name="send" className="rtl:rotate-180" />
          </Button>
        )}
      </div>
      <div className="mt-1.5 flex items-center justify-between text-[11px] text-ink-faint">
        <span>
          {text.length}/{MAX_MESSAGE_CHARS}
        </span>
        {messages.length > 0 && (
          <button type="button" onClick={clear} className="hover:text-ink">
            {tx("Nouvelle conversation", "محادثة جديدة")}
          </button>
        )}
      </div>
    </form>
  );
}

function Message({ m }: { m: ChatMsg }) {
  const t = useT();
  const tx = useTx();
  if (m.role === "user")
    return (
      <div className="flex justify-end">
        <p dir="auto" className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-brand-700 px-3 py-2 text-sm text-white">
          {m.content}
        </p>
      </div>
    );
  return (
    <div className="flex justify-start">
      <div
        className={cn(
          "max-w-[92%] rounded-lg border px-3 py-2 text-sm",
          m.state === "error" ? "border-danger/30 bg-danger-soft" : "border-line bg-surface",
          m.labels.includes("RECOMMANDATION_IA") && "border-warning/50",
        )}
      >
        {m.labels.length > 0 && (
          <div className="mb-1.5 flex flex-wrap gap-1">
            {m.labels.map((l) => (
              <Badge key={l} tone={answerTone(l)} dot>
                {t(`label.${l}`)}
              </Badge>
            ))}
          </div>
        )}
        {m.state === "streaming" && !m.content ? (
          <span className="inline-flex gap-1 py-1" aria-label={tx("MAJED réfléchit", "ماجد يفكر")}>
            {[0, 1, 2].map((i) => (
              <span key={i} className="h-1.5 w-1.5 animate-bounce rounded-full bg-brand-500" style={{ animationDelay: `${i * 120}ms` }} />
            ))}
          </span>
        ) : (
          <div dir="auto" className="dz-md">
            <Markdown remarkPlugins={[remarkGfm, remarkBreaks]} skipHtml>
              {m.content}
            </Markdown>
          </div>
        )}
        {m.sources.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1 border-t border-line pt-2">
            {m.sources.map((s) => (
              <span
                key={s.ref}
                title={s.ref}
                className="inline-flex max-w-full items-center gap-1 truncate rounded-md bg-subtle px-2 py-0.5 text-[11px] text-ink-muted"
              >
                <Icon name="file" size={12} />
                {s.title}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

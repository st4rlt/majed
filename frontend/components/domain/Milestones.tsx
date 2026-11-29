"use client";
// Milestone timeline: deadline, rule category + article, the readable computation, extensions, lateness.
import Badge from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icons";
import { useLang } from "@/lib/i18n";
import { categoryTone, fmtDate, useLabel, useTx } from "@/lib/labels";
import type { Milestone } from "@/lib/shapes";
import { cn } from "@/lib/cn";
import type { ReactNode } from "react";

export default function Milestones({ items, action }: { items: Milestone[]; action?: (m: Milestone) => ReactNode }) {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  if (!items.length) return <p className="p-4 text-sm text-ink-muted">{tx("Aucun jalon.", "لا توجد مراحل.")}</p>;
  return (
    <ol className="relative space-y-4 p-4 ps-8">
      <span className="absolute inset-y-6 start-[22px] w-px bg-line" aria-hidden />
      {items.map((m) => {
        const late = m.status === "OPEN" && m.days_late > 0;
        return (
          <li key={m.id} className="relative">
            <span
              className={cn(
                "absolute -start-[17px] top-1 flex h-4 w-4 items-center justify-center rounded-full border-2 bg-surface",
                m.status === "DONE" ? "border-success" : late ? "border-danger" : "border-brand-500",
              )}
              aria-hidden
            >
              {m.status === "DONE" && <Icon name="check" size={10} className="text-success" />}
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-medium text-ink">{m.title}</p>
              <Badge tone={m.status === "DONE" ? "success" : late ? "danger" : "neutral"}>
                {m.status === "DONE"
                  ? tx("Clos", "منجز")
                  : late
                    ? tx(`${m.days_late} j de retard`, `تأخير ${m.days_late} يوم`)
                    : `${tx("Échéance", "الأجل")} ${fmtDate(m.deadline, lang)}`}
              </Badge>
              {m.rule && <Badge tone={categoryTone(m.rule.category)}>{lb("DeadlineCategory", m.rule.category)}</Badge>}
              {m.rule?.article && <span className="text-xs text-ink-muted">{m.rule.article}</span>}
              {action && <span className="ms-auto">{action(m)}</span>}
            </div>
            {m.calculation && <p className="mt-1 text-xs text-ink-muted">{m.calculation}</p>}
            {m.rule?.category === "INTERNE_AFI" && (
              <p className="mt-1 text-xs text-warning">{tx("Délai interne AFI : ce n'est pas un délai légal.", "أجل داخلي بالوكالة وليس أجلا قانونيا.")}</p>
            )}
            {m.responsible && <p className="mt-0.5 text-xs text-ink-faint">{tx("Responsable", "المسؤول")} : {m.responsible.name}</p>}
            {m.extensions.map((x) => (
              <p key={x.id} className="mt-1 text-xs text-ink-muted">
                ↻ {fmtDate(x.old_deadline, lang)} → {fmtDate(x.new_deadline, lang)} · {x.reason} ({x.document_ref}) — {x.by.name}
              </p>
            ))}
          </li>
        );
      })}
    </ol>
  );
}

"use client";
// F4 — alerts centre: T-5 / T / T+5, category filter, the rule + full computation, link to the item.
// Alerts are computed by plain code from the deadline rules; closing is refused while the delay is live.
import Link from "next/link";
import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormError, Load, PageTitle, Pager, Select } from "@/components/ui/Kit";
import { errorText, patch, post, qs } from "@/lib/api";
import { isManager, useRole } from "@/lib/auth";
import { useLang } from "@/lib/i18n";
import { categoryTone, fmtDate, levelTone, useLabel, useTx } from "@/lib/labels";
import type { Alert } from "@/lib/shapes";
import type { AlertLevel, AlertStatus, DeadlineCategory, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { cn } from "@/lib/cn";

const LEVELS: AlertLevel[] = ["T_PLUS_5", "T", "T_MINUS_5"];
const CATS: DeadlineCategory[] = ["REGLEMENTAIRE", "INTERNE_AFI", "CONTRACTUEL", "INDICATIF"];
const STATUSES: AlertStatus[] = ["OPEN", "ACKNOWLEDGED", "CLOSED"];

export default function AlertsPage() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const role = useRole();
  const [level, setLevel] = useState<AlertLevel | "">("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState<AlertStatus | "">("OPEN");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const list = useApi<Page<Alert>>(`/alerts${qs({ level, category, status, page, page_size: 20 })}`);

  const update = async (a: Alert, s: AlertStatus) => {
    setError(null);
    try {
      await patch(`/alerts/${a.id}`, { status: s });
      list.reload();
    } catch (e) {
      setError(errorText(e));
    }
  };
  const recompute = async () => {
    setError(null);
    try {
      const r = await post<{ created: number; closed: number }>("/alerts/recompute");
      setInfo(tx(`${r.created} créée(s), ${r.closed} fermée(s).`, `${r.created} جديدة، ${r.closed} مغلقة.`));
      list.reload();
    } catch (e) {
      setError(errorText(e));
    }
  };

  return (
    <>
      <PageTitle
        title={tx("Alertes", "التنبيهات")}
        subtitle={tx("T-5 : 5 jours avant · T : jour de l'échéance · T+5 : 5 jours de retard", "قبل 5 أيام · يوم الأجل · بعد 5 أيام")}
        action={isManager(role) && <Button variant="secondary" onClick={() => void recompute()}>{tx("Recalculer", "إعادة الحساب")}</Button>}
      />
      {info && <p className="mb-3 text-sm text-success">{info}</p>}
      <FormError message={error} />
      <div className="mb-3 mt-2 flex flex-wrap gap-2">
        <div className="flex rounded-md border border-line bg-surface p-0.5">
          {(["", ...LEVELS] as const).map((l) => (
            <button key={l} onClick={() => { setLevel(l); setPage(1); }} aria-pressed={level === l}
              className={cn("rounded px-3 py-1.5 text-sm", level === l ? "bg-brand-700 text-white" : "text-ink-muted hover:bg-subtle")}>
              {l ? lb("AlertLevel", l) : tx("Tous niveaux", "كل المستويات")}
            </button>
          ))}
        </div>
        <Select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} aria-label={tx("Catégorie", "الصنف")}>
          <option value="">{tx("Toutes catégories", "كل الأصناف")}</option>
          {CATS.map((c) => <option key={c} value={c}>{lb("DeadlineCategory", c)}</option>)}
        </Select>
        <Select value={status} onChange={(e) => { setStatus(e.target.value as AlertStatus | ""); setPage(1); }} aria-label={tx("Statut", "الحالة")}>
          <option value="">{tx("Tous statuts", "كل الحالات")}</option>
          {STATUSES.map((s) => <option key={s} value={s}>{lb("AlertStatus", s)}</option>)}
        </Select>
      </div>
      <Load {...list} empty={(p) => p.items.length === 0}>
        {(p) => (
          <div className="space-y-2">
            {p.items.map((a) => {
              const href = a.tender ? `/tenders/${a.tender.id}` : a.project ? `/projects/${a.project.id}` : null;
              return (
                <Card key={a.id} className={cn("border-s-4", a.level === "T_PLUS_5" ? "border-s-danger" : a.level === "T" ? "border-s-warning" : "border-s-brand-500")}>
                  <div className="flex flex-wrap items-start gap-3 p-4">
                    <Badge tone={levelTone(a.level)}>{lb("AlertLevel", a.level)}</Badge>
                    <div className="min-w-0 flex-1">
                      <p className="font-medium">
                        {href ? <Link href={href} className="text-brand-700 hover:underline">{a.tender?.ref ?? a.project?.title}</Link> : "—"} — {a.milestone.title}
                      </p>
                      <p className="mt-1 text-xs text-ink-muted">{a.calculation}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                        {a.rule && <Badge tone={categoryTone(a.rule.category)}>{a.rule.category_label}</Badge>}
                        {a.rule?.article && <span className="text-ink-muted">{a.rule.article}{a.rule.version ? ` — ${a.rule.version}` : ""}</span>}
                        <span className="text-ink-muted">· {tx("échéance", "الأجل")} {fmtDate(a.deadline, lang)}</span>
                        {a.days_late > 0 && <span className="font-medium text-danger">· {tx(`${a.days_late} j de retard`, `تأخير ${a.days_late} يوم`)}</span>}
                        {a.responsible && <span className="text-ink-muted">· {a.responsible.name}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge>{lb("AlertStatus", a.status)}</Badge>
                      {isManager(role) && a.status === "OPEN" && <Button size="sm" variant="ghost" onClick={() => void update(a, "ACKNOWLEDGED")}>{tx("Pris en compte", "تم الاطلاع")}</Button>}
                      {isManager(role) && a.status !== "CLOSED" && <Button size="sm" variant="ghost" onClick={() => void update(a, "CLOSED")}>{tx("Fermer", "إغلاق")}</Button>}
                    </div>
                  </div>
                </Card>
              );
            })}
            <Pager page={p.page} pageSize={p.page_size} total={p.total} onPage={setPage} />
          </div>
        )}
      </Load>
    </>
  );
}

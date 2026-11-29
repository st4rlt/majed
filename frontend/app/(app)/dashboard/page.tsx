"use client";
// Dashboard: hub + chat bar, then one overview per role (same matrix as the server, docs/MAJED_contract.md):
// Super Admin = decisions and administration, DG = steering, agent = own work.
import Link from "next/link";
import Badge from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import { Kpi, Load, PageTitle } from "@/components/ui/Kit";
import { entityHref, TaskBoard, TaskForm } from "@/components/domain/Tasks";
import Hub from "@/components/domain/Hub";
import ChatBar from "@/components/chat/ChatBar";
import { useAuth } from "@/lib/auth";
import { useLang } from "@/lib/i18n";
import { declTone, fmtDate, fmtDateTime, levelTone, stageTone, useLabel, useTx } from "@/lib/labels";
import type { Alert, AuditEntry, DashboardSummary, Declaration, DeadlineRule, Task } from "@/lib/shapes";
import type { AlertLevel, AoStage, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const STAGES: AoStage[] = ["PLAN", "PUBLICATION", "OUVERTURE", "EVALUATION", "CONTROLE_CM", "CONSEIL_ADMIN", "ATTRIBUE", "CONTRAT_SIGNE", "INFRUCTUEUX"];
const LEVELS: AlertLevel[] = ["T_PLUS_5", "T", "T_MINUS_5"];

export default function DashboardPage() {
  const me = useAuth((s) => s.me)!;
  return (
    <>
      <Hub />
      <ChatBar />
      <div id="overview" className="scroll-mt-4" />
      {me.role === "SUPER_ADMIN" ? <AdminOverview /> : me.role === "ADMIN_DG" ? <SteeringOverview /> : <AgentOverview />}
    </>
  );
}

/** DG: steering — tenders by stage, delays, urgent alerts, task assignment and the agents' board. */
function SteeringOverview() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const sum = useApi<DashboardSummary>("/dashboard/summary");
  const alerts = useApi<Page<Alert>>("/alerts?status=OPEN&page_size=6");
  const tasks = useApi<Page<Task>>("/tasks?page_size=100");

  return (
    <>
      <PageTitle
        title={tx("Pilotage", "القيادة")}
        subtitle={
          sum.data?.data_as_of
            ? tx(`Tableau de suivi AFI daté du ${fmtDate(sum.data.data_as_of, lang)}`, `جدول المتابعة بتاريخ ${fmtDate(sum.data.data_as_of, lang)}`)
            : tx("Aucun tableau de suivi importé pour l'instant.", "لم يتم توريد جدول المتابعة بعد.")
        }
      />
      <Load {...sum}>
        {(s) => {
          const launched = STAGES.filter((x) => x !== "PLAN").reduce((n, x) => n + (s.tenders_by_stage[x] ?? 0), 0);
          const maxStage = Math.max(1, ...STAGES.map((x) => s.tenders_by_stage[x] ?? 0));
          return (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <Kpi icon="folder" label={tx("Appels d'offres lancés", "طلبات عروض معلنة")} value={launched} hint={tx(`${s.tenders_in_plan_not_launched} au plan, non lancés`, `${s.tenders_in_plan_not_launched} بالمخطط غير معلنة`)} />
                <Kpi icon="alert" tone={s.late_milestones ? "danger" : "success"} label={tx("Jalons en retard", "مراحل متأخرة")} value={s.late_milestones} />
                <Kpi icon="clipboard" tone="warning" label={tx("Déclarations en cours", "تصاريح بصدد المعالجة")} value={s.pending_declarations} hint={tx(`${s.pending_approvals} à approuver`, `${s.pending_approvals} للمصادقة`)} />
                <Kpi icon="bell" tone={s.alerts.T_PLUS_5 ? "danger" : "brand"} label={tx("Alertes ouvertes", "تنبيهات مفتوحة")} value={LEVELS.reduce((n, l) => n + (s.alerts[l] ?? 0), 0)} hint={`T+5 : ${s.alerts.T_PLUS_5 ?? 0} · T : ${s.alerts.T ?? 0} · T-5 : ${s.alerts.T_MINUS_5 ?? 0}`} />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader title={tx("Appels d'offres par étape", "طلبات العروض حسب المرحلة")} subtitle={tx("Source : tableau de suivi AFI", "المصدر: جدول المتابعة")} />
                  <ul className="space-y-2 p-4">
                    {STAGES.map((st) => {
                      const n = s.tenders_by_stage[st] ?? 0;
                      return (
                        <li key={st}>
                          <Link href={`/tenders?stage=${st}`} className="grid grid-cols-[150px_1fr_32px] items-center gap-2 text-sm hover:text-brand-700">
                            <span className="truncate text-ink-muted">{lb("AoStage", st)}</span>
                            <span className="h-2.5 rounded-full bg-subtle">
                              <span
                                className={`block h-full rounded-full ${stageTone(st) === "success" ? "bg-success" : stageTone(st) === "danger" ? "bg-danger" : stageTone(st) === "neutral" ? "bg-ink-faint" : "bg-brand-600"}`}
                                style={{ width: `${(n / maxStage) * 100}%` }}
                              />
                            </span>
                            <span className="text-end font-medium">{n}</span>
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                </Card>
                <Card>
                  <CardHeader
                    title={tx("Alertes les plus urgentes", "التنبيهات الأكثر استعجالا")}
                    action={<Link href="/alerts" className="text-xs text-brand-700 hover:underline">{tx("Tout voir", "عرض الكل")}</Link>}
                  />
                  <Load {...alerts} empty={(p) => p.items.length === 0}>
                    {(p) => (
                      <ul className="divide-y divide-line">
                        {p.items.map((a) => (
                          <li key={a.id} className="flex items-start gap-3 px-4 py-2.5 text-sm">
                            <Badge tone={levelTone(a.level)}>{lb("AlertLevel", a.level)}</Badge>
                            <div className="min-w-0">
                              <p className="truncate font-medium">
                                {a.tender?.ref ?? a.project?.title} — {a.milestone.title}
                              </p>
                              <p className="truncate text-xs text-ink-muted">
                                {a.rule ? lb("DeadlineCategory", a.rule.category) : ""} {a.rule?.article ? `· ${a.rule.article}` : ""}
                                {a.days_late > 0 && ` · ${tx(`${a.days_late} j de retard`, `تأخير ${a.days_late} يوم`)}`}
                              </p>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </Load>
                </Card>
              </div>
              <p className="text-[11px] text-ink-faint">
                {tx("Calculé le", "محسوب في")} {fmtDateTime(s.updated_at, lang)} · {tx("délais et alertes calculés par code, pas par l'IA", "الآجال والتنبيهات محسوبة آليا وليس بالذكاء الاصطناعي")}
              </p>
            </div>
          );
        }}
      </Load>

      <div className="mt-4 grid gap-4">
        <Card>
          <CardHeader title={tx("Assigner une tâche à un agent", "إسناد مهمة إلى عون")} />
          <TaskForm onCreated={tasks.reload} />
        </Card>
        <Card>
          <CardHeader title={tx("Tâches des agents", "مهام الأعوان")} />
          <Load {...tasks}>{(p) => <TaskBoard tasks={p.items} onChange={tasks.reload} />}</Load>
        </Card>
      </div>
    </>
  );
}

/** Super Admin: decisions and administration — approval queue, legal base, internal rules, Excel import, audit. */
function AdminOverview() {
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  const sum = useApi<DashboardSummary>("/dashboard/summary");
  const queue = useApi<Page<Declaration>>("/declarations?status=PENDING_SUPER_ADMIN_APPROVAL&page_size=20");
  const drafts = useApi<Page<unknown>>("/kb/sources?publish_status=DRAFT&page_size=1");
  const published = useApi<Page<unknown>>("/kb/sources?publish_status=PUBLISHED&page_size=1");
  const rules = useApi<DeadlineRule[]>("/deadline-rules");
  const audit = useApi<Page<AuditEntry>>("/audit?page_size=6");
  const inactive = rules.data?.filter((r) => !r.active) ?? null;
  const admin: [string, string, string][] = [
    ["/knowledge?tab=sources", tx("Publier les textes juridiques", "نشر النصوص القانونية"), tx("un brouillon n'est jamais cité", "المسودة لا يُستشهد بها")],
    ["/knowledge?tab=rules", tx("Activer une règle interne", "تفعيل قاعدة داخلية"), tx("avec la référence de la note DG", "بمرجع مذكرة الإدارة العامة")],
    ["/knowledge?tab=import", tx("Importer le tableau Excel", "توريد جدول Excel"), tx("tableau de suivi des marchés", "جدول متابعة الصفقات")],
    ["/tenders", tx("Gérer les appels d'offres", "إدارة طلبات العروض"), tx("plan annuel et étapes", "المخطط السنوي والمراحل")],
  ];

  return (
    <>
      <PageTitle title={tx("Décisions et administration", "القرارات والإدارة")} subtitle={tx("Ce qui attend une décision du Super Admin", "ما ينتظر قرار المشرف العام")} />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi icon="clipboard" tone={queue.data?.total ? "warning" : "success"} label={tx("Déclarations à approuver", "تصاريح للمصادقة")} value={queue.data?.total ?? "—"} hint={tx("approuver, rejeter ou demander un complément", "مصادقة أو رفض أو طلب استكمال")} />
        <Kpi icon="scale" tone={drafts.data?.total ? "warning" : "success"} label={tx("Textes juridiques en brouillon", "نصوص قانونية في المسودة")} value={drafts.data?.total ?? "—"} hint={tx(`${published.data?.total ?? "—"} publiés, cités par le chat`, `${published.data?.total ?? "—"} منشورة`)} />
        <Kpi icon="bell" tone="brand" label={tx("Règles de délai inactives", "قواعد آجال غير مفعلة")} value={inactive?.length ?? "—"} hint={tx("une règle interne attend une note DG validée", "قاعدة داخلية تنتظر مذكرة مصادق عليها")} />
        <Kpi icon="folder" tone="brand" label={tx("Tableau de suivi importé", "جدول المتابعة الموَرَّد")} value={sum.data?.data_as_of ? fmtDate(sum.data.data_as_of, lang) : "—"} hint={tx("date de la feuille Excel", "تاريخ ورقة Excel")} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <DeclList title={tx("File d'approbation", "قائمة المصادقة")} q={queue} />
        <Card>
          <CardHeader title={tx("Administration", "الإدارة")} />
          <ul className="divide-y divide-line text-sm">
            {admin.map(([href, label, hint]) => (
              <li key={href}>
                <Link href={href} className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-subtle">
                  <span className="font-medium text-brand-700">{label}</span>
                  <span className="text-xs text-ink-muted">{hint}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>
      <Card className="mt-4">
        <CardHeader title={tx("Dernières actions (audit)", "آخر العمليات")} action={<Link href="/audit" className="text-xs text-brand-700 hover:underline">{tx("Tout voir", "عرض الكل")}</Link>} />
        <Load {...audit} empty={(p) => p.items.length === 0}>
          {(p) => (
            <ul className="divide-y divide-line">
              {p.items.map((a) => (
                <li key={a.id} className="flex items-center gap-3 px-4 py-2 text-sm">
                  <code className="text-xs text-ink">{a.action}</code>
                  <span className="min-w-0 flex-1 truncate text-ink-muted">{a.user?.name ?? tx("système", "النظام")}</span>
                  <span className="text-xs text-ink-faint">{fmtDateTime(a.created_at, lang)}</span>
                </li>
              ))}
            </ul>
          )}
        </Load>
      </Card>
    </>
  );
}

/** Agent AFI: own work — tasks given by the DG, declarations to verify, alerts on projects. */
function AgentOverview() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const tasks = useApi<Page<Task>>("/tasks?page_size=100");
  const decls = useApi<Page<Declaration>>("/declarations?page_size=20");
  const alerts = useApi<Page<Alert>>("/alerts?status=OPEN&page_size=6");
  const open = tasks.data?.items.filter((t) => t.status !== "DONE") ?? null;
  const toVerify = decls.data?.items.filter((d) => ["SUBMITTED", "UNDER_REVIEW", "NEEDS_MORE_INFORMATION"].includes(d.status)) ?? null;
  const late = alerts.data ? alerts.data.items.filter((a) => a.level === "T_PLUS_5").length : null;

  return (
    <>
      <PageTitle title={tx("Mon travail", "عملي")} subtitle={tx("Vos tâches, vos vérifications et les délais des projets", "مهامك وعمليات التثبت وآجال المشاريع")} />
      <div className="grid gap-3 sm:grid-cols-3">
        <Kpi icon="check" tone={open?.length ? "warning" : "success"} label={tx("Mes tâches ouvertes", "مهامي المفتوحة")} value={open?.length ?? "—"} />
        <Kpi icon="clipboard" tone={toVerify?.length ? "warning" : "success"} label={tx("Déclarations à vérifier", "تصاريح للتثبت")} value={toVerify?.length ?? "—"} hint={tx("rapport puis envoi au Super Admin", "تقرير ثم إرسال للمشرف العام")} />
        <Kpi icon="alert" tone={late ? "danger" : "success"} label={tx("Jalons de projet en retard", "مراحل مشاريع متأخرة")} value={late ?? "—"} hint={tx(`${alerts.data?.total ?? "—"} alertes projet ouvertes`, `${alerts.data?.total ?? "—"} تنبيهات مفتوحة`)} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title={tx("Mes tâches", "مهامي")} action={<Link href="/tasks" className="text-xs text-brand-700 hover:underline">{tx("Tableau", "اللوحة")}</Link>} />
          <Load {...tasks} empty={(p) => p.items.every((t) => t.status === "DONE")}>
            {(p) => (
              <ul className="divide-y divide-line">
                {p.items.filter((t) => t.status !== "DONE").map((t) => (
                  <li key={t.id} className="px-4 py-2.5 text-sm">
                    <Link href={entityHref(t.entity_type, t.entity_id) ?? "/tasks"} className="font-medium text-brand-700 hover:underline">
                      {t.title}
                    </Link>
                    <p className="text-xs text-ink-muted">
                      {lb("Priority", t.priority)} · {lb("TaskStatus", t.status)} · {fmtDate(t.due_date, lang)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Load>
        </Card>
        <DeclList title={tx("Déclarations qui me concernent", "التصاريح التي تخصني")} q={decls} />
      </div>
      <Card className="mt-4">
        <CardHeader title={tx("Alertes sur les projets", "تنبيهات المشاريع")} action={<Link href="/alerts" className="text-xs text-brand-700 hover:underline">{tx("Tout voir", "عرض الكل")}</Link>} />
        <Load {...alerts} empty={(p) => p.items.length === 0}>
          {(p) => (
            <ul className="divide-y divide-line">
              {p.items.map((a) => (
                <li key={a.id} className="flex items-start gap-3 px-4 py-2.5 text-sm">
                  <Badge tone={levelTone(a.level)}>{lb("AlertLevel", a.level)}</Badge>
                  <div className="min-w-0">
                    <Link href={a.project ? `/projects/${a.project.id}` : "/alerts"} className="block truncate font-medium hover:text-brand-700">
                      {a.project?.title} — {a.milestone.title}
                    </Link>
                    <p className="truncate text-xs text-ink-muted">
                      {fmtDate(a.deadline, lang)}
                      {a.days_late > 0 && ` · ${tx(`${a.days_late} j de retard`, `تأخير ${a.days_late} يوم`)}`}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Load>
      </Card>
    </>
  );
}

function DeclList({ title, q }: { title: string; q: ReturnType<typeof useApi<Page<Declaration>>> }) {
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  return (
    <Card>
      <CardHeader title={title} />
      <Load {...q} empty={(p) => p.items.length === 0}>
        {(p) => (
          <ul className="divide-y divide-line">
            {p.items.map((d) => (
              <li key={d.id} className="flex items-center gap-3 px-4 py-2.5 text-sm">
                <Link href={`/declarations/${d.id}`} className="min-w-0 flex-1 truncate text-brand-700 hover:underline">
                  #{d.id} — {d.description}
                </Link>
                <Badge tone={declTone(d.status)}>{lb("DeclarationStatus", d.status)}</Badge>
                <span className="text-xs text-ink-faint">{fmtDate(d.submitted_at, lang)}</span>
              </li>
            ))}
          </ul>
        )}
      </Load>
    </Card>
  );
}

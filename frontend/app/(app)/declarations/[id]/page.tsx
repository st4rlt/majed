"use client";
// Declaration file: what was declared, milestone + rule, AI draft (orange banner, never a decision),
// agent report, Super Admin decision (confirm dialog), history. Buttons follow the state machine of the
// contract; the server refuses anything else (409 / 403), so a hidden button is only a convenience.
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icons";
import { Input, Textarea } from "@/components/ui/Input";
import { Dialog, Field, FormError, Load, Notice, PageTitle, Select } from "@/components/ui/Kit";
import DeclarationForm from "@/components/domain/DeclarationForm";
import Milestones from "@/components/domain/Milestones";
import { TaskForm } from "@/components/domain/Tasks";
import { errorText, post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useBot } from "@/lib/botStore";
import { useLang } from "@/lib/i18n";
import { declTone, fmtDateTime, useLabel, useTx } from "@/lib/labels";
import type { AiAnalysis, DeclarationDetail } from "@/lib/shapes";
import type { DecisionKind, ReportVerdict } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function DeclarationPage() {
  const { id } = useParams<{ id: string }>();
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const me = useAuth((s) => s.me)!;
  const bot = useBot();
  const res = useApi<DeclarationDetail>(`/declarations/${id}`);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [decision, setDecision] = useState<DecisionKind | null>(null);
  const [assigning, setAssigning] = useState(false);

  const act = async (key: string, path: string, body?: unknown) => {
    setBusy(key);
    setError(null);
    try {
      await post(path, body);
      res.reload();
      return true;
    } catch (e) {
      setError(errorText(e));
      return false;
    } finally {
      setBusy(null);
    }
  };

  const analyse = async () => {
    bot.setMood("thinking");
    bot.say(tx("J'analyse la déclaration… (brouillon, à valider par vous)", "أحلل التصريح… (مسودة للمصادقة)"), 0);
    const ok = await act("ai", `/declarations/${id}/ai-analysis`);
    bot.say(null);
    bot.setMood(ok ? "happy" : "sad", 2000);
  };

  return (
    <Load {...res}>
      {(d) => {
        const assigned = d.assigned_to?.id === me.id;
        const submitter = d.submitted_by.id === me.id;
        const sa = me.role === "SUPER_ADMIN";
        const ai = d.ai_analyses.at(-1);
        return (
          <>
            <PageTitle
              title={tx(`Déclaration #${d.id}`, `التصريح عدد ${d.id}`)}
              subtitle={d.project && <Link className="text-brand-700 hover:underline" href={`/projects/${d.project.id}`} dir="auto">{d.project.title}</Link>}
              action={<Badge tone={declTone(d.status)} dot>{lb("DeclarationStatus", d.status)}</Badge>}
            />
            <FormError message={error} />
            <div className="mt-2 grid gap-4 lg:grid-cols-3">
              <div className="space-y-4 lg:col-span-2">
                <Card>
                  <CardHeader title={tx("Ce qui est déclaré", "المصرّح به")} subtitle={`${d.submitted_by.name} · ${fmtDateTime(d.submitted_at, lang)}`} />
                  <p dir="auto" className="whitespace-pre-wrap p-4 text-sm">{d.description}</p>
                  {d.attachments.length > 0 && (
                    <ul className="flex flex-wrap gap-2 border-t border-line p-4">
                      {d.attachments.map((a) => (
                        <li key={a.id} className="inline-flex items-center gap-1.5 rounded-md bg-subtle px-2 py-1 text-xs">
                          <Icon name="file" size={13} /> {a.name}{a.ref ? ` · ${a.ref}` : ""}
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="border-t border-line px-4 py-2 text-xs text-warning">
                    {tx("Déclaré, non validé tant que le Super Admin n'a pas approuvé. Le délai continue de courir.", "مصرّح به وغير مصادق عليه إلى حين مصادقة المشرف العام. الأجل يتواصل.")}
                  </p>
                </Card>

                {/* actions */}
                <Card>
                  <CardHeader title={tx("Actions", "الإجراءات")} subtitle={d.assigned_to ? tx(`Vérificateur : ${d.assigned_to.name}`, `المتثبت: ${d.assigned_to.name}`) : tx("Aucun vérificateur assigné", "لا يوجد متثبت")} />
                  <div className="flex flex-wrap gap-2 p-4">
                    {me.role === "ADMIN_DG" && !["APPROVED", "PUBLISHED", "REJECTED"].includes(d.status) && (
                      <Button variant="secondary" onClick={() => setAssigning(true)}>{tx("Assigner à un agent", "إسناد إلى عون")}</Button>
                    )}
                    {assigned && d.status === "SUBMITTED" && (
                      <Button loading={busy === "start"} onClick={() => void act("start", `/declarations/${id}/start-review`)}>{tx("Commencer la vérification", "بدء التثبت")}</Button>
                    )}
                    {assigned && d.status === "UNDER_REVIEW" && (
                      <Button variant="secondary" loading={busy === "ai"} onClick={() => void analyse()}>
                        <Icon name="sparkle" size={16} /> {tx("Analyse IA (brouillon)", "تحليل آلي (مسودة)")}
                      </Button>
                    )}
                    {assigned && d.status === "VERIFIED" && (
                      <Button loading={busy === "send"} onClick={() => void act("send", `/declarations/${id}/send`)}>{tx("Envoyer au Super Admin", "إرسال إلى المشرف العام")}</Button>
                    )}
                    {sa && d.status === "PENDING_SUPER_ADMIN_APPROVAL" && !submitter && (
                      <>
                        <Button onClick={() => setDecision("APPROVE")}><Icon name="check" size={16} />{lb("DecisionKind", "APPROVE")}</Button>
                        <Button variant="secondary" onClick={() => setDecision("MORE_INFO")}>{lb("DecisionKind", "MORE_INFO")}</Button>
                        <Button variant="danger" onClick={() => setDecision("REJECT")}>{lb("DecisionKind", "REJECT")}</Button>
                      </>
                    )}
                    {sa && d.status === "PENDING_SUPER_ADMIN_APPROVAL" && submitter && (
                      <p className="text-sm text-ink-muted">{tx("Vous avez soumis cette déclaration : un autre Super Admin doit décider.", "قدّمت هذا التصريح: يجب أن يقرر مشرف آخر.")}</p>
                    )}
                    {sa && d.status === "APPROVED" && (
                      <Button loading={busy === "publish"} onClick={() => void act("publish", `/declarations/${id}/publish`)}>{tx("Publier", "نشر")}</Button>
                    )}
                    {!["SUBMITTED", "UNDER_REVIEW", "VERIFIED", "PENDING_SUPER_ADMIN_APPROVAL", "APPROVED"].includes(d.status) && !(submitter && d.status === "NEEDS_MORE_INFORMATION") && (
                      <p className="text-sm text-ink-muted">{tx("Aucune action disponible pour vous à cette étape.", "لا يوجد إجراء متاح لك في هذه المرحلة.")}</p>
                    )}
                  </div>
                  {assigned && d.status === "UNDER_REVIEW" && <ReportForm id={d.id} ai={ai} onDone={res.reload} />}
                  {submitter && d.status === "NEEDS_MORE_INFORMATION" && (
                    <div className="border-t border-line p-4">
                      <p className="mb-3 text-sm font-medium">{tx("Compléter la déclaration", "استكمال التصريح")}</p>
                      <DeclarationForm path={`/declarations/${id}/complement`} onDone={res.reload} submitLabel={tx("Envoyer le complément", "إرسال الاستكمال")} />
                    </div>
                  )}
                </Card>

                {ai && <AiPanel ai={ai} />}

                {d.reports.map((r) => (
                  <Card key={r.id}>
                    <CardHeader title={tx("Rapport de l'agent", "تقرير العون")} subtitle={`${r.author.name} · ${fmtDateTime(r.created_at, lang)}`} action={<Badge tone={declTone(r.verdict)}>{lb("ReportVerdict", r.verdict)}</Badge>} />
                    <p dir="auto" className="whitespace-pre-wrap p-4 text-sm">{r.observations}</p>
                    {r.missing.length > 0 && <p className="px-4 pb-4 text-xs text-warning">{tx("Manquant", "ناقص")} : {r.missing.join(" · ")}</p>}
                  </Card>
                ))}
                {d.decisions.map((x) => (
                  <Card key={x.id}>
                    <CardHeader title={tx("Décision du Super Admin", "قرار المشرف العام")} subtitle={`${x.decided_by.name} · ${fmtDateTime(x.created_at, lang)}`} action={<Badge tone={x.decision === "APPROVE" ? "success" : x.decision === "REJECT" ? "danger" : "warning"}>{lb("DecisionKind", x.decision)}</Badge>} />
                    {x.comment && <p dir="auto" className="p-4 text-sm">{x.comment}</p>}
                  </Card>
                ))}
              </div>

              <div className="space-y-4">
                {d.milestone && (
                  <Card>
                    <CardHeader title={tx("Jalon concerné", "المرحلة المعنية")} />
                    <Milestones items={[d.milestone]} />
                  </Card>
                )}
                <Card>
                  <CardHeader title={tx("Historique", "السجل")} />
                  <ol className="space-y-2 p-4 text-xs">
                    {d.history.map((h, i) => (
                      <li key={i} className="border-s-2 border-brand-200 ps-3">
                        <p className="font-medium text-ink">{h.action.replace("declaration.", "")}{h.to ? ` → ${lb("DeclarationStatus", h.to)}` : ""}</p>
                        <p className="text-ink-muted">{h.by?.name ?? "—"} · {fmtDateTime(h.at, lang)}</p>
                        {h.comment && <p dir="auto" className="text-ink-muted">« {h.comment} »</p>}
                      </li>
                    ))}
                  </ol>
                </Card>
              </div>
            </div>

            <Dialog open={!!decision} onClose={() => setDecision(null)} title={decision ? `${lb("DecisionKind", decision)} — ${tx("confirmation", "تأكيد")}` : ""}>
              {decision && (
                <DecisionForm
                  decision={decision}
                  busy={busy === "decision"}
                  onConfirm={async (comment) => {
                    if (await act("decision", `/declarations/${id}/decision`, { decision, comment })) setDecision(null);
                  }}
                />
              )}
            </Dialog>
            <Dialog open={assigning} onClose={() => setAssigning(false)} title={tx("Assigner la vérification", "إسناد التثبت")}>
              <TaskForm preset={{ entity_type: "declaration", entity_id: d.id }} onCreated={() => { setAssigning(false); res.reload(); }} />
            </Dialog>
          </>
        );
      }}
    </Load>
  );
}

function AiPanel({ ai }: { ai: AiAnalysis }) {
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  return (
    <Card className="border-warning/50">
      <div className="flex items-center gap-2 rounded-t-lg bg-warning px-4 py-2 text-sm font-semibold text-white">
        <Icon name="sparkle" size={16} /> {tx("Recommandation IA — projet à valider", "توصية الذكاء الاصطناعي — مشروع للمصادقة")}
      </div>
      <div className="space-y-3 p-4 text-sm">
        <p dir="auto"><span className="font-medium">{tx("Constat", "المعاينة")} : </span>{ai.constat}</p>
        {ai.preuves.length > 0 && <List title={tx("Preuves citées", "الإثباتات")} items={ai.preuves} />}
        {ai.references.length > 0 && <List title={tx("Références", "المراجع")} items={ai.references} />}
        {ai.elements_manquants.length > 0 && <List title={tx("Éléments manquants", "عناصر ناقصة")} items={ai.elements_manquants} />}
        <p dir="auto" className="rounded-md bg-warning-soft p-3 text-warning">{ai.recommandation}</p>
        <div className="flex items-center gap-2 text-xs text-ink-muted">
          <span>{tx("Confiance", "الثقة")}</span>
          <span className="h-1.5 w-24 rounded-full bg-subtle"><span className="block h-full rounded-full bg-warning" style={{ width: `${Math.round(ai.confiance * 100)}%` }} /></span>
          <span>{Math.round(ai.confiance * 100)} %</span>
          <span className="ms-auto">{ai.model} · {fmtDateTime(ai.created_at, lang)}</span>
        </div>
        <p className="text-xs text-ink-faint">{tx("L'IA ne voit que les noms des pièces, pas leur contenu (confiance plafonnée à 70 %). Elle ne décide rien.", "الذكاء الاصطناعي يرى أسماء المرفقات فقط ولا يقرر شيئا.")}</p>
      </div>
    </Card>
  );
}

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <p className="font-medium">{title}</p>
      <ul className="ms-5 list-disc text-ink-muted">{items.map((x, i) => <li key={i} dir="auto">{x}</li>)}</ul>
    </div>
  );
}

function ReportForm({ id, ai, onDone }: { id: number; ai?: AiAnalysis; onDone: () => void }) {
  const tx = useTx();
  const lb = useLabel();
  const [verdict, setVerdict] = useState<ReportVerdict>("VERIFIED");
  const [observations, setObservations] = useState("");
  const [missing, setMissing] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await post(`/declarations/${id}/report`, { verdict, observations, missing: missing.split("\n").map((x) => x.trim()).filter(Boolean) });
      onDone();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="grid gap-3 border-t border-line p-4">
      <p className="text-sm font-medium">{tx("Mon rapport de vérification", "تقرير التثبت")}</p>
      {ai && (
        <Notice>
          {tx("Le brouillon IA peut aider, mais c'est votre rapport : relisez et corrigez.", "مسودة الذكاء الاصطناعي للمساعدة فقط: التقرير تقريرك.")}{" "}
          <button type="button" className="underline" onClick={() => { setObservations(ai.constat); setMissing(ai.elements_manquants.join("\n")); }}>
            {tx("Reprendre le constat IA", "استعمال معاينة الذكاء الاصطناعي")}
          </button>
        </Notice>
      )}
      <Field label={tx("Verdict", "الرأي")}>
        <Select value={verdict} onChange={(e) => setVerdict(e.target.value as ReportVerdict)}>
          {(["VERIFIED", "NEEDS_MORE_INFORMATION", "REJECTED"] as const).map((v) => <option key={v} value={v}>{lb("ReportVerdict", v)}</option>)}
        </Select>
      </Field>
      <Field label={tx("Observations", "الملاحظات")}><Textarea rows={4} required minLength={5} value={observations} onChange={(e) => setObservations(e.target.value)} /></Field>
      <Field label={tx("Pièces manquantes (une par ligne)", "الوثائق الناقصة (واحدة في كل سطر)")}><Textarea rows={2} value={missing} onChange={(e) => setMissing(e.target.value)} /></Field>
      <FormError message={error} />
      <Button type="submit" loading={busy}>{tx("Enregistrer le rapport", "حفظ التقرير")}</Button>
    </form>
  );
}

function DecisionForm({ decision, busy, onConfirm }: { decision: DecisionKind; busy: boolean; onConfirm: (comment: string) => void }) {
  const tx = useTx();
  const [comment, setComment] = useState("");
  const needs = decision !== "APPROVE";
  return (
    <form onSubmit={(e) => { e.preventDefault(); onConfirm(comment); }} className="grid gap-3">
      <p className="text-sm text-ink-muted">
        {decision === "APPROVE"
          ? tx("Approuver clôt le jalon et ferme ses alertes. Cette décision est enregistrée dans l'historique.", "المصادقة تختم المرحلة وتغلق تنبيهاتها.")
          : tx("Le motif est obligatoire (5 caractères minimum) et sera visible par l'agent.", "السبب إجباري.")}
      </p>
      <Field label={needs ? tx("Motif", "السبب") : tx("Commentaire (facultatif)", "تعليق (اختياري)")}>
        <Input required={needs} minLength={needs ? 5 : undefined} value={comment} onChange={(e) => setComment(e.target.value)} />
      </Field>
      <Button type="submit" variant={decision === "REJECT" ? "danger" : "primary"} loading={busy}>{tx("Confirmer", "تأكيد")}</Button>
    </form>
  );
}

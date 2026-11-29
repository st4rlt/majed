"use client";
// Project detail, two variants: Entrepreneur (market, winner, contract) / Investisseur (investor, land, commitments).
// Milestone timeline; managers add steps (by rule or by hand) and extend deadlines (reason + dated document);
// an agent or the Super Admin declares a step done (declaration -> verification -> approval).
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Dialog, Field, FormError, Load, PageTitle, Select } from "@/components/ui/Kit";
import DeclarationForm from "@/components/domain/DeclarationForm";
import Milestones from "@/components/domain/Milestones";
import { errorText, post } from "@/lib/api";
import { isManager, useRole } from "@/lib/auth";
import { useLang } from "@/lib/i18n";
import { declTone, fmtDate, fmtMoney, useLabel, useTx } from "@/lib/labels";
import type { DeadlineRule, Declaration, Milestone, Project, UserRef } from "@/lib/shapes";
import type { Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function ProjectPage() {
  const { id } = useParams<{ id: string }>();
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const role = useRole();
  const res = useApi<Project>(`/projects/${id}`);
  const decls = useApi<Page<Declaration>>(`/declarations?project_id=${id}&page_size=50`);
  const [adding, setAdding] = useState(false);
  const [extending, setExtending] = useState<Milestone | null>(null);
  const [declaring, setDeclaring] = useState<Milestone | null>(null);
  const refresh = () => {
    res.reload();
    decls.reload();
  };
  const canDeclare = role === "AGENT_AFI" || role === "SUPER_ADMIN";

  return (
    <Load {...res}>
      {(p) => (
        <>
          <PageTitle
            title={<span dir="auto">{p.title}</span>}
            subtitle={`${lb("ProjectType", p.type)} · ${lb("ProjectStatus", p.status)}`}
            action={isManager(role) && <Button onClick={() => setAdding(true)}>{tx("Ajouter un jalon", "إضافة مرحلة")}</Button>}
          />
          <div className="grid gap-4 lg:grid-cols-3">
            <Card>
              <CardHeader title={p.type === "ENTREPRENEUR" ? tx("Marché", "الصفقة") : tx("Dossier investisseur", "ملف المستثمر")} />
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 p-4 text-sm">
                {p.type === "ENTREPRENEUR" ? (
                  <>
                    <dt className="text-ink-muted">{tx("Entreprise", "المقاولة")}</dt><dd dir="auto">{p.company ?? "—"}</dd>
                    <dt className="text-ink-muted">{tx("Appel d'offres", "طلب العروض")}</dt>
                    <dd>{p.tender_id ? (isManager(role) ? <Link className="text-brand-700 hover:underline" href={`/tenders/${p.tender_id}`}>{p.tender_ref ?? `#${p.tender_id}`}</Link> : (p.tender_ref ?? `#${p.tender_id}`)) : "—"}{p.lot_no ? ` · ${tx("lot", "قسط")} ${p.lot_no}` : ""}</dd>
                    <dt className="text-ink-muted">{tx("Montant", "المبلغ")}</dt><dd>{fmtMoney(p.contract_amount)}</dd>
                  </>
                ) : (
                  <>
                    <dt className="text-ink-muted">{tx("Investisseur", "المستثمر")}</dt><dd dir="auto">{p.investor ?? "—"}</dd>
                    <dt className="text-ink-muted">{tx("Dossier", "الملف")}</dt><dd>{p.file_ref ?? "—"}</dd>
                    <dt className="text-ink-muted">{tx("Terrain", "المقسم")}</dt><dd>{p.land_ref ?? "—"}</dd>
                    <dt className="text-ink-muted">{tx("Engagements", "التعهدات")}</dt><dd dir="auto" className="whitespace-pre-wrap">{p.commitments ?? "—"}</dd>
                  </>
                )}
                <dt className="text-ink-muted">{tx("Avancement", "التقدم")}</dt><dd>{p.progress_pct}%</dd>
                <dt className="text-ink-muted">{tx("Créé", "أنشئ")}</dt><dd>{fmtDate(p.created_at, lang)}{p.created_by ? ` · ${p.created_by.name}` : ""}</dd>
              </dl>
            </Card>
            <Card className="lg:col-span-2">
              <CardHeader title={tx("Étapes et délais", "المراحل والآجال")} />
              <Milestones
                items={p.milestones}
                action={(m) =>
                  m.status === "OPEN" && (
                    <span className="flex gap-1">
                      {canDeclare && <Button size="sm" variant="secondary" onClick={() => setDeclaring(m)}>{tx("Déclarer", "تصريح")}</Button>}
                      {isManager(role) && m.deadline && <Button size="sm" variant="ghost" onClick={() => setExtending(m)}>{tx("Prolonger", "تمديد")}</Button>}
                    </span>
                  )
                }
              />
            </Card>
          </div>

          <Card className="mt-4">
            <CardHeader title={tx("Déclarations", "التصاريح")} />
            <Load {...decls} empty={(d) => d.items.length === 0}>
              {(d) => (
                <ul className="divide-y divide-line">
                  {d.items.map((x) => (
                    <li key={x.id} className="flex items-center gap-3 px-4 py-2.5 text-sm">
                      <Link href={`/declarations/${x.id}`} className="min-w-0 flex-1 truncate text-brand-700 hover:underline">#{x.id} — {x.description}</Link>
                      <Badge tone={declTone(x.status)}>{lb("DeclarationStatus", x.status)}</Badge>
                      <span className="text-xs text-ink-faint">{x.submitted_by.name} · {fmtDate(x.submitted_at, lang)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Load>
          </Card>

          <Dialog open={adding} onClose={() => setAdding(false)} title={tx("Ajouter un jalon", "إضافة مرحلة")}>
            <MilestoneForm projectId={p.id} onDone={() => { setAdding(false); refresh(); }} />
          </Dialog>
          <Dialog open={!!extending} onClose={() => setExtending(null)} title={tx("Prolonger l'échéance", "تمديد الأجل")}>
            {extending && <ExtendForm m={extending} onDone={() => { setExtending(null); refresh(); }} />}
          </Dialog>
          <Dialog open={!!declaring} onClose={() => setDeclaring(null)} title={declaring ? `${tx("Déclarer", "تصريح")} : ${declaring.title}` : ""}>
            {declaring && <DeclarationForm path="/declarations" milestoneId={declaring.id} onDone={() => { setDeclaring(null); refresh(); }} />}
          </Dialog>
        </>
      )}
    </Load>
  );
}

function MilestoneForm({ projectId, onDone }: { projectId: number; onDone: () => void }) {
  const tx = useTx();
  const lb = useLabel();
  const rules = useApi<DeadlineRule[]>("/deadline-rules");
  const users = useApi<UserRef[]>("/users?role=AGENT_AFI");
  const [f, setF] = useState({ title: "", rule_id: "", trigger_date: "", deadline: "", responsible_id: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const rule = rules.data?.find((r) => String(r.id) === f.rule_id);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await post(`/projects/${projectId}/milestones`, {
        title: f.title,
        rule_id: f.rule_id ? Number(f.rule_id) : null,
        trigger_date: f.rule_id ? f.trigger_date || null : null,
        deadline: f.rule_id ? null : f.deadline || null,
        responsible_id: f.responsible_id ? Number(f.responsible_id) : null,
      });
      onDone();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="grid gap-3">
      <Field label={tx("Intitulé", "العنوان")}><Input required minLength={3} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
      <Field label={tx("Règle de délai (facultatif)", "قاعدة الأجل (اختياري)")} hint={tx("Avec une règle, l'échéance est calculée par MAJED à partir du déclencheur.", "مع قاعدة، يحسب ماجد الأجل آليا.")}>
        <Select value={f.rule_id} onChange={(e) => setF({ ...f, rule_id: e.target.value })}>
          <option value="">{tx("— Échéance saisie à la main —", "— أجل يدوي —")}</option>
          {rules.data?.map((r) => (
            <option key={r.id} value={r.id} disabled={!r.active}>
              {r.title} · {r.days} {lb("DayUnit", r.unit)} · {lb("DeadlineCategory", r.category)}{r.active ? "" : ` (${tx("inactive", "غير مفعلة")})`}
            </option>
          ))}
        </Select>
      </Field>
      {rule ? (
        <Field label={tx(`Date du déclencheur : ${rule.trigger}`, `تاريخ الانطلاق: ${rule.trigger}`)} hint={[rule.article, rule.version].filter(Boolean).join(" — ")}>
          <Input type="date" required value={f.trigger_date} onChange={(e) => setF({ ...f, trigger_date: e.target.value })} />
        </Field>
      ) : (
        <Field label={tx("Échéance", "الأجل")}><Input type="date" value={f.deadline} onChange={(e) => setF({ ...f, deadline: e.target.value })} /></Field>
      )}
      <Field label={tx("Responsable", "المسؤول")}>
        <Select value={f.responsible_id} onChange={(e) => setF({ ...f, responsible_id: e.target.value })}>
          <option value="">—</option>
          {users.data?.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
        </Select>
      </Field>
      <FormError message={error} />
      <Button type="submit" loading={busy}>{tx("Ajouter", "إضافة")}</Button>
    </form>
  );
}

function ExtendForm({ m, onDone }: { m: Milestone; onDone: () => void }) {
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  const [f, setF] = useState({ new_deadline: "", reason: "", document_ref: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await post(`/milestones/${m.id}/extend`, f);
      onDone();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="grid gap-3">
      <p className="text-sm text-ink-muted">{tx("Échéance actuelle", "الأجل الحالي")} : {fmtDate(m.deadline, lang)}</p>
      <Field label={tx("Nouvelle échéance", "الأجل الجديد")}><Input type="date" required value={f.new_deadline} onChange={(e) => setF({ ...f, new_deadline: e.target.value })} /></Field>
      <Field label={tx("Motif", "السبب")}><Input required minLength={5} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></Field>
      <Field label={tx("Document daté (référence)", "الوثيقة المؤرخة (المرجع)")}><Input required minLength={3} value={f.document_ref} onChange={(e) => setF({ ...f, document_ref: e.target.value })} /></Field>
      <FormError message={error} />
      <Button type="submit" loading={busy}>{tx("Prolonger", "تمديد")}</Button>
    </form>
  );
}

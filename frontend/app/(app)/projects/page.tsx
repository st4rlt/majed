"use client";
// F3 — projects: Entrepreneur (works contracts from awarded lots) and Investisseur (land acquisitions).
import Link from "next/link";
import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icons";
import { Input, Textarea } from "@/components/ui/Input";
import { Dialog, Field, FormError, Load, PageTitle, Pager, Select, Table, Td, Th } from "@/components/ui/Kit";
import { errorText, post, qs } from "@/lib/api";
import { isManager, useRole } from "@/lib/auth";
import { useLabel, useTx } from "@/lib/labels";
import { PROJECT_STATUSES, type Project, type ProjectSummary } from "@/lib/shapes";
import type { Page, ProjectType } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useRouter } from "next/navigation";

export default function ProjectsPage() {
  const tx = useTx();
  const lb = useLabel();
  const role = useRole();
  const [type, setType] = useState<ProjectType | "">("");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const list = useApi<Page<ProjectSummary>>(`/projects${qs({ type, status, q: q.trim(), page, page_size: 15 })}`);

  return (
    <>
      <PageTitle
        title={tx("Projets", "المشاريع")}
        subtitle={tx("Suivi des marchés de travaux (entrepreneurs) et des acquisitions de terrains (investisseurs)", "متابعة صفقات الأشغال واقتناءات الأراضي")}
        action={isManager(role) && <Button onClick={() => setCreating(true)}><Icon name="plus" size={16} />{tx("Nouveau projet", "مشروع جديد")}</Button>}
      />
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
          <div className="flex rounded-md border border-line p-0.5" role="tablist">
            {(["", "ENTREPRENEUR", "INVESTISSEUR"] as const).map((x) => (
              <button key={x} role="tab" aria-selected={type === x} onClick={() => { setType(x); setPage(1); }}
                className={`rounded px-3 py-1.5 text-sm ${type === x ? "bg-brand-700 text-white" : "text-ink-muted hover:bg-subtle"}`}>
                {x ? lb("ProjectType", x) : tx("Tous", "الكل")}
              </button>
            ))}
          </div>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label={tx("Statut", "الحالة")}>
            <option value="">{tx("Tous les statuts", "كل الحالات")}</option>
            {PROJECT_STATUSES.map((s) => <option key={s} value={s}>{lb("ProjectStatus", s)}</option>)}
          </Select>
          <Input type="search" className="dz-search max-w-xs" placeholder={tx("Rechercher…", "بحث…")} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        </div>
        <Load {...list} empty={(p) => p.items.length === 0}>
          {(p) => (
            <>
              <Table>
                <thead>
                  <tr>
                    <Th>{tx("Projet", "المشروع")}</Th>
                    <Th>{tx("Type", "النوع")}</Th>
                    <Th>{tx("Titulaire", "صاحب المشروع")}</Th>
                    <Th>{tx("Statut", "الحالة")}</Th>
                    <Th>{tx("Avancement", "التقدم")}</Th>
                    <Th>{tx("Retards", "التأخير")}</Th>
                  </tr>
                </thead>
                <tbody>
                  {p.items.map((x) => (
                    <tr key={x.id}>
                      <Td className="max-w-md"><Link href={`/projects/${x.id}`} className="line-clamp-2 font-medium text-brand-700 hover:underline" dir="auto">{x.title}</Link></Td>
                      <Td><Badge tone={x.type === "ENTREPRENEUR" ? "brand" : "success"}>{lb("ProjectType", x.type)}</Badge></Td>
                      <Td><span dir="auto">{x.company ?? x.investor ?? "—"}</span></Td>
                      <Td className="text-ink-muted">{lb("ProjectStatus", x.status)}</Td>
                      <Td>
                        <div className="flex items-center gap-2">
                          <span className="h-1.5 w-20 rounded-full bg-subtle"><span className="block h-full rounded-full bg-brand-600" style={{ width: `${x.progress_pct}%` }} /></span>
                          <span className="text-xs text-ink-muted">{x.progress_pct}%</span>
                        </div>
                      </Td>
                      <Td>{x.late_milestones ? <Badge tone="danger">{x.late_milestones}/{x.milestones}</Badge> : <span className="text-xs text-ink-faint">0/{x.milestones}</span>}</Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              <Pager page={p.page} pageSize={p.page_size} total={p.total} onPage={setPage} />
            </>
          )}
        </Load>
      </Card>
      <Dialog open={creating} onClose={() => setCreating(false)} title={tx("Nouveau projet", "مشروع جديد")}>
        <ProjectForm onDone={() => setCreating(false)} />
      </Dialog>
    </>
  );
}

function ProjectForm({ onDone }: { onDone: () => void }) {
  const tx = useTx();
  const lb = useLabel();
  const router = useRouter();
  const [f, setF] = useState({ type: "INVESTISSEUR" as ProjectType, title: "", company: "", investor: "", contract_amount: "", file_ref: "", land_ref: "", commitments: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ent = f.type === "ENTREPRENEUR";

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = ent
        ? { type: f.type, title: f.title, company: f.company, contract_amount: f.contract_amount ? Number(f.contract_amount) : null }
        : { type: f.type, title: f.title, investor: f.investor, file_ref: f.file_ref || null, land_ref: f.land_ref || null, commitments: f.commitments || null };
      const p = await post<Project>("/projects", body);
      onDone();
      router.push(`/projects/${p.id}`);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="grid gap-3">
      <Field label={tx("Type", "النوع")}>
        <Select value={f.type} onChange={(e) => setF({ ...f, type: e.target.value as ProjectType })}>
          <option value="INVESTISSEUR">{lb("ProjectType", "INVESTISSEUR")}</option>
          <option value="ENTREPRENEUR">{lb("ProjectType", "ENTREPRENEUR")}</option>
        </Select>
      </Field>
      <Field label={tx("Intitulé", "العنوان")}><Input required minLength={3} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
      {ent ? (
        <>
          <Field label={tx("Entreprise titulaire", "المقاولة")}><Input required value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} /></Field>
          <Field label={tx("Montant du contrat (DT)", "مبلغ العقد")}><Input type="number" min={0} step="0.001" value={f.contract_amount} onChange={(e) => setF({ ...f, contract_amount: e.target.value })} /></Field>
        </>
      ) : (
        <>
          <Field label={tx("Investisseur", "المستثمر")}><Input required value={f.investor} onChange={(e) => setF({ ...f, investor: e.target.value })} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={tx("Réf. dossier", "مرجع الملف")}><Input value={f.file_ref} onChange={(e) => setF({ ...f, file_ref: e.target.value })} /></Field>
            <Field label={tx("Terrain / lot", "المقسم")}><Input value={f.land_ref} onChange={(e) => setF({ ...f, land_ref: e.target.value })} /></Field>
          </div>
          <Field label={tx("Engagements", "التعهدات")}><Textarea rows={3} value={f.commitments} onChange={(e) => setF({ ...f, commitments: e.target.value })} /></Field>
        </>
      )}
      <FormError message={error} />
      <Button type="submit" loading={busy}>{tx("Créer", "إنشاء")}</Button>
    </form>
  );
}

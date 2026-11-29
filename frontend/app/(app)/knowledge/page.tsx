"use client";
// Knowledge base: legal sources (publish = SUPER_ADMIN), search in the published texts, deadline rules
// (activate an internal AFI rule only with a validated DG note), art. 50 threshold tool, Excel import.
import { useState } from "react";
import { useSearchParams } from "next/navigation";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icons";
import { Input } from "@/components/ui/Input";
import { Dialog, Field, FormError, Load, Notice, PageTitle, Pager, Select, Table, Td, Th } from "@/components/ui/Kit";
import { errorText, post, qs, upload, get } from "@/lib/api";
import { useRole } from "@/lib/auth";
import { useLang } from "@/lib/i18n";
import { categoryTone, fmtDate, fmtMoney, useLabel, useTx } from "@/lib/labels";
import { THRESHOLD_NATURES, type DeadlineRule, type ImportResult, type LegalDoc, type LegalHit, type ThresholdNature, type ThresholdResult } from "@/lib/shapes";
import type { Page, SourceRank } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { cn } from "@/lib/cn";

type Tab = "search" | "sources" | "rules" | "threshold" | "import";

export default function KnowledgePage() {
  const tx = useTx();
  const role = useRole();
  const asked = useSearchParams().get("tab") as Tab | null;
  const [tab, setTab] = useState<Tab>(asked && ["search", "sources", "rules", "threshold", "import"].includes(asked) ? asked : "search");
  const tabs: [Tab, string][] = [
    ["search", tx("Recherche juridique", "بحث قانوني")],
    ["sources", tx("Sources", "المصادر")],
    ["rules", tx("Règles de délai", "قواعد الآجال")],
    ["threshold", tx("Seuils art. 50", "عتبات الفصل 50")],
    ...(role === "SUPER_ADMIN" ? ([["import", tx("Import Excel", "توريد Excel")]] as [Tab, string][]) : []),
  ];
  return (
    <>
      <PageTitle title={tx("Base de connaissances", "قاعدة المعارف")} subtitle={tx("Décret 2014-1039 (version initiale 2014), guides ONMP, documents internes AFI", "الأمر 1039 لسنة 2014، أدلة المرصد، الوثائق الداخلية")} />
      <div className="mb-4 flex flex-wrap gap-1 border-b border-line" role="tablist">
        {tabs.map(([k, l]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={cn("-mb-px border-b-2 px-3 py-2 text-sm", tab === k ? "border-brand-700 font-medium text-brand-700" : "border-transparent text-ink-muted hover:text-ink")}>
            {l}
          </button>
        ))}
      </div>
      {tab === "search" && <Search />}
      {tab === "sources" && <Sources />}
      {tab === "rules" && <Rules />}
      {tab === "threshold" && <Threshold />}
      {tab === "import" && <Import />}
    </>
  );
}

function Search() {
  const tx = useTx();
  const lb = useLabel();
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<LegalHit[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!q.trim()) return;
    setBusy(true);
    setError(null);
    try {
      setHits((await get<{ items: LegalHit[] }>(`/kb/search${qs({ q: q.trim(), k: 6 })}`)).items);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <form onSubmit={run} className="flex gap-2 border-b border-line p-3">
        <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={tx("ex. délai de l'avis de la commission des marchés", "مثال: أجل رأي لجنة الصفقات")} />
        <Button type="submit" loading={busy}><Icon name="search" size={16} />{tx("Chercher", "بحث")}</Button>
      </form>
      <FormError message={error} />
      {hits && hits.length === 0 && <p className="p-4 text-sm text-ink-muted">{tx("Aucun passage pertinent dans les sources publiées.", "لا يوجد مقطع مناسب في المصادر المنشورة.")}</p>}
      <ul className="divide-y divide-line">
        {hits?.map((h, i) => (
          <li key={i} className="p-4">
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-medium">{h.title}</p>
              <Badge tone={h.rank === "REGLEMENTAIRE" ? "brand" : h.rank === "DOCTRINE_ONMP" ? "success" : "warning"}>{lb("SourceRank", h.rank)}</Badge>
              <Badge tone={h.status === "EN_VIGUEUR" ? "success" : "warning"}>{lb("SourceStatus", h.status)}</Badge>
            </div>
            <p className="mt-0.5 text-xs text-ink-muted">{h.citation}</p>
            <p dir="auto" className="mt-2 line-clamp-5 whitespace-pre-wrap text-sm">{h.text}</p>
          </li>
        ))}
      </ul>
      {hits && hits.some((h) => h.rank === "REGLEMENTAIRE") && (
        <div className="p-4 pt-0"><Notice>{tx("Texte initial de 2014 : à vérifier sur la version consolidée (modifications 2018-416 non intégrées).", "النص الأصلي لسنة 2014: يجب التثبت من الصيغة المنقحة.")}</Notice></div>
      )}
    </Card>
  );
}

function Sources() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const role = useRole();
  const [rank, setRank] = useState<SourceRank | "">("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<LegalDoc | null>(null);
  const list = useApi<Page<LegalDoc>>(`/kb/sources${qs({ rank, page, page_size: 25 })}`);
  const publish = async (d: LegalDoc) => {
    setError(null);
    try {
      await post(`/kb/sources/${d.id}/publish`);
      list.reload();
    } catch (e) {
      setError(errorText(e));
    }
  };
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
        <Select value={rank} onChange={(e) => { setRank(e.target.value as SourceRank | ""); setPage(1); }} aria-label={tx("Rang", "الرتبة")}>
          <option value="">{tx("Tous les rangs", "كل الرتب")}</option>
          {(["REGLEMENTAIRE", "DOCTRINE_ONMP", "INTERNE_AFI", "CONTRACTUEL"] as const).map((r) => <option key={r} value={r}>{lb("SourceRank", r)}</option>)}
        </Select>
        <p className="text-xs text-ink-muted">{tx("Seules les sources publiées par le Super Admin sont utilisées par le chat.", "يستعمل المساعد المصادر المنشورة فقط.")}</p>
      </div>
      <FormError message={error} />
      <Load {...list} empty={(p) => p.items.length === 0}>
        {(p) => (
          <>
            <Table>
              <thead><tr><Th>{tx("Titre", "العنوان")}</Th><Th>{tx("Rang", "الرتبة")}</Th><Th>{tx("Version", "الصيغة")}</Th><Th>{tx("Publication", "النشر")}</Th><Th /></tr></thead>
              <tbody>
                {p.items.map((d) => (
                  <tr key={d.id}>
                    <Td><button className="text-start text-brand-700 hover:underline" onClick={async () => setView(await get<LegalDoc>(`/kb/sources/${d.id}`).catch(() => d))}>{d.title}</button>{d.article && <span className="block text-xs text-ink-muted">{d.article}</span>}</Td>
                    <Td><Badge tone={d.rank === "REGLEMENTAIRE" ? "brand" : d.rank === "DOCTRINE_ONMP" ? "success" : "warning"}>{lb("SourceRank", d.rank)}</Badge></Td>
                    <Td className="max-w-xs text-xs text-ink-muted">{d.version} · {lb("SourceStatus", d.status)}</Td>
                    <Td><Badge tone={d.publish_status === "PUBLISHED" ? "success" : "neutral"}>{lb("PublishStatus", d.publish_status)}</Badge><span className="block text-[11px] text-ink-faint">{fmtDate(d.created_at, lang)}</span></Td>
                    <Td>{role === "SUPER_ADMIN" && d.publish_status !== "PUBLISHED" && <Button size="sm" variant="secondary" onClick={() => void publish(d)}>{tx("Publier", "نشر")}</Button>}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pager page={p.page} pageSize={p.page_size} total={p.total} onPage={setPage} />
          </>
        )}
      </Load>
      <Dialog open={!!view} onClose={() => setView(null)} title={view?.title ?? ""}>
        {view && <><p className="mb-2 text-xs text-ink-muted">{view.ref} — {view.version}</p><pre dir="auto" className="max-h-[60vh] overflow-y-auto whitespace-pre-wrap font-sans text-sm">{view.text ?? "—"}</pre></>}
      </Dialog>
    </Card>
  );
}

function Rules() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const role = useRole();
  const rules = useApi<DeadlineRule[]>("/deadline-rules");
  const [activating, setActivating] = useState<DeadlineRule | null>(null);
  return (
    <Card>
      <CardHeader title={tx("Règles de délai", "قواعد الآجال")} subtitle={tx("Chaque règle : catégorie, source, déclencheur, unité. Un délai interne n'est jamais un délai légal.", "لكل قاعدة صنف ومصدر وتاريخ انطلاق ووحدة.")} />
      <Load {...rules}>
        {(rs) => (
          <Table>
            <thead><tr><Th>{tx("Règle", "القاعدة")}</Th><Th>{tx("Catégorie", "الصنف")}</Th><Th>{tx("Délai", "الأجل")}</Th><Th>{tx("Source", "المصدر")}</Th><Th>{tx("État", "الحالة")}</Th></tr></thead>
            <tbody>
              {rs.map((r) => (
                <tr key={r.id}>
                  <Td>{r.title}<span className="block font-mono text-[11px] text-ink-faint">{r.code}</span></Td>
                  <Td><Badge tone={categoryTone(r.category)}>{lb("DeadlineCategory", r.category)}</Badge></Td>
                  <Td className="text-ink-muted">{r.days} {lb("DayUnit", r.unit)}<span className="block text-xs">{r.direction === "before" ? tx("avant", "قبل") : tx("après", "بعد")} : {r.trigger}</span></Td>
                  <Td className="max-w-xs text-xs text-ink-muted">{[r.article, r.version].filter(Boolean).join(" — ") || "—"}{r.comment && <span className="block italic">{r.comment}</span>}</Td>
                  <Td>
                    {r.active ? <Badge tone="success">{tx("Active", "مفعلة")}</Badge> : <Badge tone="warning">{tx("Inactive", "غير مفعلة")}</Badge>}
                    {r.note_ref && <span className="block text-[11px] text-ink-faint">{r.note_ref} · {fmtDate(r.note_date, lang)}</span>}
                    {role === "SUPER_ADMIN" && !r.active && r.category === "INTERNE_AFI" && <Button size="sm" variant="ghost" className="mt-1" onClick={() => setActivating(r)}>{tx("Activer", "تفعيل")}</Button>}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Load>
      <Dialog open={!!activating} onClose={() => setActivating(null)} title={tx("Activer une règle interne", "تفعيل قاعدة داخلية")}>
        {activating && <ActivateForm rule={activating} onDone={() => { setActivating(null); rules.reload(); }} />}
      </Dialog>
    </Card>
  );
}

function ActivateForm({ rule, onDone }: { rule: DeadlineRule; onDone: () => void }) {
  const tx = useTx();
  const [f, setF] = useState({ note_ref: "", note_date: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <form className="grid gap-3" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      setError(null);
      try { await post(`/deadline-rules/${rule.id}/activate`, f); onDone(); } catch (err) { setError(errorText(err)); } finally { setBusy(false); }
    }}>
      <Notice>{tx("Ce délai reste une règle interne AFI : il ne devient pas légal. Il faut la note de la DG qui l'a validé.", "يبقى هذا الأجل قاعدة داخلية وليس قانونيا.")}</Notice>
      <p className="text-sm font-medium">{rule.title}</p>
      <Field label={tx("Référence de la note DG", "مرجع مذكرة الإدارة العامة")}><Input required minLength={3} value={f.note_ref} onChange={(e) => setF({ ...f, note_ref: e.target.value })} /></Field>
      <Field label={tx("Date de la note", "تاريخ المذكرة")}><Input type="date" required value={f.note_date} onChange={(e) => setF({ ...f, note_date: e.target.value })} /></Field>
      <FormError message={error} />
      <Button type="submit" loading={busy}>{tx("Activer", "تفعيل")}</Button>
    </form>
  );
}

function Threshold() {
  const tx = useTx();
  const lb = useLabel();
  const [nature, setNature] = useState<ThresholdNature>("TRAVAUX");
  const [amount, setAmount] = useState("");
  const [res, setRes] = useState<ThresholdResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  return (
    <Card>
      <CardHeader title={tx("Procédure simplifiée — seuils de l'art. 50", "الإجراءات المبسطة — عتبات الفصل 50")} subtitle={tx("Calcul fait par le code (bornes incluses), pas par l'IA", "حساب آلي")} />
      <form className="flex flex-wrap items-end gap-3 p-4" onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        try { setRes(await post<ThresholdResult>("/tools/threshold-check", { nature, amount_ttc: Number(amount) })); } catch (err) { setError(errorText(err)); }
      }}>
        <Field label={tx("Nature", "الصنف")}>
          <Select value={nature} onChange={(e) => setNature(e.target.value as ThresholdNature)}>
            {THRESHOLD_NATURES.map((n) => <option key={n} value={n}>{lb("ThresholdNature", n)}</option>)}
          </Select>
        </Field>
        <Field label={tx("Montant estimé TTC (DT)", "المبلغ التقديري (د)")}><Input type="number" min={0} step="0.001" required value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
        <Button type="submit">{tx("Vérifier", "تحقق")}</Button>
      </form>
      <div className="px-4 pb-4"><FormError message={error} /></div>
      {res && (
        <div className="space-y-2 border-t border-line p-4 text-sm">
          <div className="flex items-center gap-2">
            <Badge tone={res.eligible ? "success" : "danger"} dot>{res.eligible ? tx("Éligible", "مؤهل") : tx("Non éligible", "غير مؤهل")}</Badge>
            <span className="text-ink-muted">{fmtMoney(res.range.min)} → {fmtMoney(res.range.max)}</span>
          </div>
          <p>{res.explanation}</p>
          <p className="text-ink-muted">{res.commission}</p>
          <p className="text-xs text-ink-muted">{tx("Source", "المصدر")} : {tx("Décret 2014-1039", "الأمر 1039 لسنة 2014")}, {res.article} — {res.version}</p>
          <Notice>{res.warning}</Notice>
        </div>
      )}
    </Card>
  );
}

function Import() {
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  return (
    <Card>
      <CardHeader title={tx("Importer le tableau de suivi AFI (.xlsx)", "توريد جدول المتابعة")} subtitle={tx("Feuille « آجال الصفقات ». Ré-import = mise à jour, chaque cellule garde sa source.", "ورقة آجال الصفقات")} />
      <form className="flex flex-wrap items-center gap-3 p-4" onSubmit={async (e) => {
        e.preventDefault();
        if (!file) return;
        setBusy(true);
        setError(null);
        try { setRes(await upload<ImportResult>("/kb/import-excel", file)); } catch (err) { setError(errorText(err)); } finally { setBusy(false); }
      }}>
        <input type="file" accept=".xlsx" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="text-sm file:me-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-brand-700" />
        <Button type="submit" loading={busy} disabled={!file}><Icon name="upload" size={16} />{tx("Importer", "توريد")}</Button>
      </form>
      <div className="px-4 pb-4"><FormError message={error} /></div>
      {res && (
        <div className="space-y-2 border-t border-line p-4 text-sm">
          <p className="font-medium text-success">{tx(`Import n° ${res.run_id} terminé`, `تم التوريد عدد ${res.run_id}`)} — {tx("tableau daté du", "بتاريخ")} {fmtDate(res.snapshot_date, lang)}</p>
          <p className="text-ink-muted">
            {res.counts.tenders} {tx("lignes du plan", "سطر بالمخطط")} · {res.counts.launched} {tx("AO lancés", "طلب معلن")} · {res.counts.lots} {tx("lots", "قسط")} · {res.counts.events} {tx("événements", "حدث")} · {res.counts.projects} {tx("projets", "مشروع")}
          </p>
          {res.warnings.length > 0 && <Notice><ul className="list-disc ps-4">{res.warnings.map((w, i) => <li key={i} dir="auto">{w}</li>)}</ul></Notice>}
        </div>
      )}
    </Card>
  );
}

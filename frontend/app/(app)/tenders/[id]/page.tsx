"use client";
// Tender detail: identity, lots (winner, amount, CM / CA), events with their source cell, computed milestones.
import Link from "next/link";
import { useParams } from "next/navigation";
import Badge from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import { Load, PageTitle, Table, Td, Th } from "@/components/ui/Kit";
import Milestones from "@/components/domain/Milestones";
import { useLang } from "@/lib/i18n";
import { fmtDate, fmtMoney, stageTone, useLabel, useTx } from "@/lib/labels";
import type { Tender } from "@/lib/shapes";
import { useApi } from "@/lib/useApi";

const KIND: Record<string, [string, string]> = {
  plan_insertion: ["Inscription au plan", "الإدراج بالمخطط"],
  not_in_plan: ["Hors plan", "خارج المخطط"],
  tuneps_insertion: ["Publication TUNEPS", "النشر على تونيبس"],
  opening: ["Ouverture des plis", "فتح العروض"],
  sent_to_evaluation: ["Envoi à l'évaluation", "الإحالة على التقييم"],
  evaluation_report_received: ["Rapport d'évaluation reçu", "استلام تقرير التقييم"],
  cm_submission: ["Soumission à la commission des marchés", "العرض على لجنة الصفقات"],
  ca_decision: ["Décision du conseil d'administration", "قرار مجلس الإدارة"],
  pdg_signature: ["Signature du PDG", "إمضاء الرئيس المدير العام"],
  finance_registration: ["Enregistrement aux finances", "التسجيل بالقباضة"],
};

export default function TenderPage() {
  const { id } = useParams<{ id: string }>();
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const res = useApi<Tender>(`/tenders/${id}`);

  return (
    <Load {...res}>
      {(t) => (
        <>
          <PageTitle
            title={t.ref ?? tx(`Plan n° ${t.plan_no}`, `مخطط ${t.plan_no}`)}
            subtitle={<span dir="auto">{t.object}</span>}
            action={<Badge tone={stageTone(t.stage)}>{lb("AoStage", t.stage)}</Badge>}
          />
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-1">
              <CardHeader title={tx("Identité", "البطاقة")} />
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 p-4 text-sm">
                <dt className="text-ink-muted">{tx("N° au plan", "رقم المخطط")}</dt><dd>{t.plan_no}</dd>
                <dt className="text-ink-muted">{tx("Nature", "الصنف")}</dt><dd>{lb("TenderNature", t.nature)}</dd>
                <dt className="text-ink-muted">{tx("Type", "النوع")}</dt><dd>{lb("MarketKind", t.market_kind)}</dd>
                <dt className="text-ink-muted">{tx("Délai d'exécution", "أجل الإنجاز")}</dt><dd>{t.contract_days ? tx(`${t.contract_days} jours`, `${t.contract_days} يوم`) : "—"}</dd>
                <dt className="text-ink-muted">{tx("Validité des offres", "صلوحية العروض")}</dt><dd>{fmtDate(t.validity_deadline, lang)}</dd>
                <dt className="text-ink-muted">{tx("Montant estimé TTC", "الكلفة التقديرية")}</dt><dd>{fmtMoney(t.estimated_amount_ttc)}</dd>
                <dt className="text-ink-muted">{tx("Statut des données", "حالة المعطيات")}</dt><dd>{lb("PublishStatus", t.validation)}</dd>
                {t.source?.row && (
                  <>
                    <dt className="text-ink-muted">{tx("Source", "المصدر")}</dt>
                    <dd className="text-xs text-ink-muted">{tx(`Tableau AFI, ligne ${t.source.row}`, `جدول المتابعة، السطر ${t.source.row}`)}</dd>
                  </>
                )}
              </dl>
              {t.progress_text && <p dir="auto" className="border-t border-line p-4 text-sm text-ink-muted">{t.progress_text}</p>}
            </Card>
            <Card className="lg:col-span-2">
              <CardHeader title={tx("Jalons et délais", "المراحل والآجال")} subtitle={tx("Calcul déterministe : règle, article et source affichés", "حساب آلي مع ذكر القاعدة والفصل")} />
              <Milestones items={t.milestones} />
            </Card>
          </div>

          <Card className="mt-4">
            <CardHeader title={tx("Lots", "الأقساط")} />
            {t.lots.length ? (
              <Table>
                <thead>
                  <tr>
                    <Th>{tx("Lot", "القسط")}</Th>
                    <Th>{tx("Attributaire", "صاحب الصفقة")}</Th>
                    <Th>{tx("Montant", "المبلغ")}</Th>
                    <Th>{tx("Statut", "الحالة")}</Th>
                    <Th>{tx("CM / CA", "لجنة / مجلس")}</Th>
                    <Th>{tx("Projet", "المشروع")}</Th>
                  </tr>
                </thead>
                <tbody>
                  {t.lots.map((l) => (
                    <tr key={l.id}>
                      <Td>{l.lot_no ?? "—"} <span dir="auto" className="block text-xs text-ink-muted">{l.label}</span></Td>
                      <Td>{l.winner ? <span dir="auto">{l.winner}</span> : "—"}</Td>
                      <Td className="whitespace-nowrap">{fmtMoney(l.amount_dt)}</Td>
                      <Td>{lb("LotStatus", l.status)}</Td>
                      <Td className="text-xs text-ink-muted">
                        {[l.cm_number, l.cm_observation].filter(Boolean).join(" · ") || "—"}
                        <br />
                        {[l.ca_number, l.ca_observation].filter(Boolean).join(" · ")}
                      </Td>
                      <Td>{l.project_id ? <Link href={`/projects/${l.project_id}`} className="text-brand-700 hover:underline">#{l.project_id}</Link> : "—"}</Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            ) : (
              <p className="p-4 text-sm text-ink-muted">{tx("Pas de lot enregistré.", "لا توجد أقساط.")}</p>
            )}
          </Card>

          <Card className="mt-4">
            <CardHeader title={tx("Événements (tableau de suivi)", "الأحداث (جدول المتابعة)")} subtitle={tx("Chaque date garde sa cellule source ; les cellules illisibles restent brutes.", "كل تاريخ يحتفظ بخليته المصدر.")} />
            <Table>
              <thead>
                <tr>
                  <Th>{tx("Étape", "المرحلة")}</Th>
                  <Th>{tx("Événement", "الحدث")}</Th>
                  <Th>{tx("Date", "التاريخ")}</Th>
                  <Th>{tx("Cellule", "الخلية")}</Th>
                </tr>
              </thead>
              <tbody>
                {t.events.map((e) => (
                  <tr key={e.id}>
                    <Td className="text-ink-muted">{lb("AoStage", e.phase)}</Td>
                    <Td>{KIND[e.kind] ? tx(...KIND[e.kind]) : e.kind}</Td>
                    <Td>{e.date ? fmtDate(e.date, lang) : <Badge tone="warning">{tx("Brut", "خام")} : {e.raw_value ?? "—"}</Badge>}</Td>
                    <Td className="font-mono text-xs text-ink-muted">{e.source_cell}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </>
      )}
    </Load>
  );
}

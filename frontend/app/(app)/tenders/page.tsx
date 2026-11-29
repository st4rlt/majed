"use client";
// F2 — tenders table: search, stage / nature filters, pagination. Data = imported AFI sheet + MAJED edits.
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import Badge from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Load, PageTitle, Pager, Select, Table, Td, Th } from "@/components/ui/Kit";
import { LoadingState } from "@/components/ui/States";
import { qs } from "@/lib/api";
import { useLang } from "@/lib/i18n";
import { fmtDate, stageTone, useLabel, useTx } from "@/lib/labels";
import type { TenderSummary } from "@/lib/shapes";
import type { AoStage, Page, TenderNature } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const STAGES: AoStage[] = ["PLAN", "PUBLICATION", "OUVERTURE", "EVALUATION", "CONTROLE_CM", "CONSEIL_ADMIN", "ATTRIBUE", "CONTRAT_SIGNE", "INFRUCTUEUX"];
const NATURES: TenderNature[] = ["NORMALE", "SIMPLIFIEE", "CADRE", "INCONNUE"];
const SIZE = 15;

function Tenders() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const params = useSearchParams();
  const [stage, setStage] = useState(params.get("stage") ?? "");
  const [nature, setNature] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const list = useApi<Page<TenderSummary>>(`/tenders${qs({ stage, nature, q: q.trim(), page, page_size: SIZE })}`);

  return (
    <>
      <PageTitle title={tx("Appels d'offres", "طلبات العروض")} subtitle={tx("Plan annuel et suivi des appels d'offres (tableau AFI)", "المخطط السنوي ومتابعة طلبات العروض")} />
      <Card>
        <div className="flex flex-wrap gap-2 border-b border-line p-3">
          <Input
            type="search"
            className="dz-search max-w-xs"
            placeholder={tx("Rechercher (réf., objet)…", "بحث (المرجع، الموضوع)…")}
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
          />
          <Select value={stage} onChange={(e) => { setStage(e.target.value); setPage(1); }} aria-label={tx("Étape", "المرحلة")}>
            <option value="">{tx("Toutes les étapes", "كل المراحل")}</option>
            {STAGES.map((s) => (
              <option key={s} value={s}>{lb("AoStage", s)}</option>
            ))}
          </Select>
          <Select value={nature} onChange={(e) => { setNature(e.target.value); setPage(1); }} aria-label={tx("Nature", "الصنف")}>
            <option value="">{tx("Toutes les natures", "كل الأصناف")}</option>
            {NATURES.map((n) => (
              <option key={n} value={n}>{lb("TenderNature", n)}</option>
            ))}
          </Select>
        </div>
        <Load {...list} empty={(p) => p.items.length === 0}>
          {(p) => (
            <>
              <Table>
                <thead>
                  <tr>
                    <Th>{tx("Réf.", "المرجع")}</Th>
                    <Th>{tx("Objet", "الموضوع")}</Th>
                    <Th>{tx("Étape", "المرحلة")}</Th>
                    <Th>{tx("Nature", "الصنف")}</Th>
                    <Th>{tx("Lots", "الأقساط")}</Th>
                    <Th>{tx("Prochaine échéance", "الأجل القادم")}</Th>
                    <Th>{tx("Alertes", "التنبيهات")}</Th>
                  </tr>
                </thead>
                <tbody>
                  {p.items.map((t) => (
                    <tr key={t.id}>
                      <Td className="whitespace-nowrap">
                        <Link href={`/tenders/${t.id}`} className="font-medium text-brand-700 hover:underline">
                          {t.ref ?? tx(`Plan n° ${t.plan_no}`, `مخطط ${t.plan_no}`)}
                        </Link>
                      </Td>
                      <Td className="max-w-md">
                        <span dir="auto" className="line-clamp-2">{t.object}</span>
                      </Td>
                      <Td><Badge tone={stageTone(t.stage)}>{lb("AoStage", t.stage)}</Badge></Td>
                      <Td className="text-ink-muted">
                        {lb("TenderNature", t.nature)}
                        {t.market_kind && <span className="block text-xs">{lb("MarketKind", t.market_kind)}</span>}
                      </Td>
                      <Td className="text-ink-muted">{t.lots ? `${t.awarded_lots}/${t.lots}` : "—"}</Td>
                      <Td className="whitespace-nowrap text-ink-muted">{fmtDate(t.next_deadline, lang)}</Td>
                      <Td>{t.open_alerts ? <Badge tone="danger" dot>{t.open_alerts}</Badge> : <span className="text-ink-faint">0</span>}</Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              <Pager page={p.page} pageSize={p.page_size} total={p.total} onPage={setPage} />
            </>
          )}
        </Load>
      </Card>
    </>
  );
}

export default function TendersPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <Tenders />
    </Suspense>
  );
}

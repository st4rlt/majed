"use client";
// Declarations list (an AFI agent only sees the ones assigned to or submitted by them: filtered by the server).
import Link from "next/link";
import { useState } from "react";
import Badge from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Load, PageTitle, Pager, Select, Table, Td, Th } from "@/components/ui/Kit";
import { qs } from "@/lib/api";
import { useLang } from "@/lib/i18n";
import { declTone, fmtDate, useLabel, useTx } from "@/lib/labels";
import type { Declaration } from "@/lib/shapes";
import type { DeclarationStatus, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const STATUSES: DeclarationStatus[] = ["SUBMITTED", "UNDER_REVIEW", "NEEDS_MORE_INFORMATION", "VERIFIED", "PENDING_SUPER_ADMIN_APPROVAL", "APPROVED", "PUBLISHED", "REJECTED"];

export default function DeclarationsPage() {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const list = useApi<Page<Declaration>>(`/declarations${qs({ status, page, page_size: 20 })}`);

  return (
    <>
      <PageTitle title={tx("Déclarations", "التصاريح")} subtitle={tx("Soumission → vérification par l'agent → décision du Super Admin", "تقديم ← تثبت العون ← قرار المشرف العام")} />
      <Card>
        <div className="border-b border-line p-3">
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label={tx("Statut", "الحالة")}>
            <option value="">{tx("Tous les statuts", "كل الحالات")}</option>
            {STATUSES.map((s) => <option key={s} value={s}>{lb("DeclarationStatus", s)}</option>)}
          </Select>
        </div>
        <Load {...list} empty={(p) => p.items.length === 0}>
          {(p) => (
            <>
              <Table>
                <thead>
                  <tr>
                    <Th>#</Th>
                    <Th>{tx("Description", "الوصف")}</Th>
                    <Th>{tx("Statut", "الحالة")}</Th>
                    <Th>{tx("Soumise par", "قدمها")}</Th>
                    <Th>{tx("Vérificateur", "المتثبت")}</Th>
                    <Th>{tx("Date", "التاريخ")}</Th>
                  </tr>
                </thead>
                <tbody>
                  {p.items.map((d) => (
                    <tr key={d.id}>
                      <Td>{d.id}</Td>
                      <Td className="max-w-md"><Link href={`/declarations/${d.id}`} className="line-clamp-2 text-brand-700 hover:underline" dir="auto">{d.description}</Link></Td>
                      <Td><Badge tone={declTone(d.status)}>{lb("DeclarationStatus", d.status)}</Badge></Td>
                      <Td className="text-ink-muted">{d.submitted_by.name}</Td>
                      <Td className="text-ink-muted">{d.assigned_to?.name ?? <span className="text-warning">{tx("Non assignée", "غير مسندة")}</span>}</Td>
                      <Td className="whitespace-nowrap text-ink-muted">{fmtDate(d.submitted_at, lang)}</Td>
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

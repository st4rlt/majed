"use client";
// Audit log (SUPER_ADMIN; the server refuses other roles): every write, who, when, before / after.
import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Load, PageTitle, Pager, Table, Td, Th } from "@/components/ui/Kit";
import { qs } from "@/lib/api";
import { useLang } from "@/lib/i18n";
import { fmtDateTime, useTx } from "@/lib/labels";
import type { AuditEntry } from "@/lib/shapes";
import type { Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function AuditPage() {
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  const [entity, setEntity] = useState("");
  const [page, setPage] = useState(1);
  const list = useApi<Page<AuditEntry>>(`/audit${qs({ entity_type: entity.trim(), page, page_size: 30 })}`);
  return (
    <>
      <PageTitle title={tx("Historique (audit)", "السجل")} subtitle={tx("Chaque écriture : qui, quand, avant / après", "كل تغيير: من، متى، قبل / بعد")} />
      <Card>
        <div className="border-b border-line p-3">
          <Input className="max-w-xs" placeholder={tx("Type d'objet (declaration, tender…)", "نوع العنصر")} value={entity} onChange={(e) => { setEntity(e.target.value); setPage(1); }} />
        </div>
        <Load {...list} empty={(p) => p.items.length === 0}>
          {(p) => (
            <>
              <Table>
                <thead>
                  <tr><Th>{tx("Date", "التاريخ")}</Th><Th>{tx("Utilisateur", "المستعمل")}</Th><Th>{tx("Action", "الإجراء")}</Th><Th>{tx("Objet", "العنصر")}</Th><Th>{tx("Détail", "التفاصيل")}</Th></tr>
                </thead>
                <tbody>
                  {p.items.map((a) => (
                    <tr key={a.id}>
                      <Td className="whitespace-nowrap text-ink-muted">{fmtDateTime(a.created_at, lang)}</Td>
                      <Td>{a.user?.name ?? tx("système", "النظام")}</Td>
                      <Td className="font-mono text-xs">{a.action}</Td>
                      <Td className="text-ink-muted">{a.entity_type} {a.entity_id ?? ""}</Td>
                      <Td>
                        {a.before_after && (
                          <details>
                            <summary className="cursor-pointer text-xs text-brand-700">{tx("voir", "عرض")}</summary>
                            <pre className="mt-1 max-w-xl overflow-x-auto whitespace-pre-wrap rounded bg-canvas p-2 text-[11px]">{JSON.stringify(a.before_after, null, 1)}</pre>
                          </details>
                        )}
                      </Td>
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

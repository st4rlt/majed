"use client";
// Task assignment form (ADMIN_DG) and the agents' task board. The server checks who may assign / update.
import Link from "next/link";
import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Input, Textarea } from "@/components/ui/Input";
import { Field, FormError, Select } from "@/components/ui/Kit";
import { errorText, patch, post } from "@/lib/api";
import { useRole } from "@/lib/auth";
import { useLang } from "@/lib/i18n";
import { fmtDate, priorityTone, useLabel, useTx } from "@/lib/labels";
import type { Declaration, ProjectSummary, Task, TaskEntity, TenderSummary, UserRef } from "@/lib/shapes";
import type { Page, Priority, TaskStatus } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const PRIORITIES: Priority[] = ["LOW", "MEDIUM", "HIGH", "URGENT"];
const STATUSES: TaskStatus[] = ["TODO", "IN_PROGRESS", "DONE", "BLOCKED"];
const ENTITIES: TaskEntity[] = ["declaration", "project", "tender"];

export function entityHref(type: TaskEntity, id: number): string | null {
  return type === "declaration" ? `/declarations/${id}` : type === "project" ? `/projects/${id}` : type === "tender" ? `/tenders/${id}` : null;
}

export function TaskForm({ onCreated, preset }: { onCreated?: () => void; preset?: { entity_type: TaskEntity; entity_id: number } }) {
  const tx = useTx();
  const lb = useLabel();
  const agents = useApi<UserRef[]>("/users?role=AGENT_AFI");
  const [entityType, setEntityType] = useState<TaskEntity>(preset?.entity_type ?? "declaration");
  const options = useApi<Page<TenderSummary | ProjectSummary | Declaration>>(
    preset ? null : entityType === "tender" ? "/tenders?page_size=200" : entityType === "project" ? "/projects?page_size=200" : "/declarations?page_size=200",
  );
  const [f, setF] = useState({ entity_id: preset ? String(preset.entity_id) : "", assigned_to: "", priority: "MEDIUM" as Priority, due_date: "", title: "", instructions: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState(false);

  const optLabel = (o: TenderSummary | ProjectSummary | Declaration) =>
    "plan_no" in o ? `${o.ref ?? o.plan_no} — ${o.object.slice(0, 60)}` : "title" in o ? o.title : `#${o.id} — ${o.description.slice(0, 50)} (${lb("DeclarationStatus", o.status)})`;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setOk(false);
    try {
      await post<Task>("/tasks", {
        entity_type: preset?.entity_type ?? entityType,
        entity_id: Number(f.entity_id),
        assigned_to: Number(f.assigned_to),
        priority: f.priority,
        due_date: f.due_date || null,
        title: f.title || null,
        instructions: f.instructions,
      });
      setOk(true);
      setF((x) => ({ ...x, title: "", instructions: "" }));
      onCreated?.();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="grid gap-3 p-4 sm:grid-cols-2">
      {!preset && (
        <>
          <Field label={tx("Objet", "الموضوع")}>
            <Select value={entityType} onChange={(e) => { setEntityType(e.target.value as TaskEntity); setF((x) => ({ ...x, entity_id: "" })); }}>
              {ENTITIES.map((x) => (
                <option key={x} value={x}>
                  {x === "declaration" ? tx("Déclaration à vérifier", "تصريح للتثبت") : x === "project" ? tx("Projet", "مشروع") : tx("Appel d'offres", "طلب عروض")}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={tx("Élément", "العنصر")}>
            <Select required value={f.entity_id} onChange={(e) => setF({ ...f, entity_id: e.target.value })}>
              <option value="">—</option>
              {options.data?.items.map((o) => (
                <option key={o.id} value={o.id}>
                  {optLabel(o)}
                </option>
              ))}
            </Select>
          </Field>
        </>
      )}
      <Field label={tx("Agent", "العون")}>
        <Select required value={f.assigned_to} onChange={(e) => setF({ ...f, assigned_to: e.target.value })}>
          <option value="">—</option>
          {agents.data?.filter((a) => a.active).map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </Select>
      </Field>
      <Field label={tx("Priorité", "الأولوية")}>
        <Select value={f.priority} onChange={(e) => setF({ ...f, priority: e.target.value as Priority })}>
          {PRIORITIES.map((p) => (
            <option key={p} value={p}>
              {lb("Priority", p)}
            </option>
          ))}
        </Select>
      </Field>
      <Field label={tx("Échéance", "الأجل")}>
        <Input type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} />
      </Field>
      <Field label={tx("Titre (facultatif)", "العنوان (اختياري)")}>
        <Input value={f.title} maxLength={200} onChange={(e) => setF({ ...f, title: e.target.value })} />
      </Field>
      <Field label={tx("Instructions", "التعليمات")} className="sm:col-span-2">
        <Textarea rows={2} required value={f.instructions} onChange={(e) => setF({ ...f, instructions: e.target.value })} />
      </Field>
      <div className="flex items-center gap-3 sm:col-span-2">
        <Button type="submit" loading={busy}>
          {tx("Assigner", "إسناد")}
        </Button>
        {ok && <span className="text-sm text-success">{tx("Tâche créée.", "تم إنشاء المهمة.")}</span>}
      </div>
      <div className="sm:col-span-2">
        <FormError message={error} />
      </div>
    </form>
  );
}

export function TaskBoard({ tasks, onChange }: { tasks: Task[]; onChange: () => void }) {
  const tx = useTx();
  const lb = useLabel();
  const lang = useLang((s) => s.lang);
  const role = useRole();
  const [error, setError] = useState<string | null>(null);

  const move = async (t: Task, status: TaskStatus) => {
    setError(null);
    try {
      await patch(`/tasks/${t.id}`, { status });
      onChange();
    } catch (e) {
      setError(errorText(e));
    }
  };

  return (
    <div className="p-4">
      <FormError message={error} />
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {STATUSES.map((s) => {
          const col = tasks.filter((t) => t.status === s);
          return (
            <section key={s} className="rounded-lg bg-canvas p-2">
              <h3 className="mb-2 flex items-center justify-between px-1 text-xs font-semibold text-ink-muted">
                {lb("TaskStatus", s)} <span>{col.length}</span>
              </h3>
              <div className="space-y-2">
                {col.map((t) => {
                  const href = entityHref(t.entity_type, t.entity_id);
                  return (
                    <article key={t.id} className="rounded-md border border-line bg-surface p-3 text-sm">
                      <div className="flex items-start justify-between gap-2">
                        {href ? (
                          <Link href={href} className="font-medium text-brand-700 hover:underline">
                            {t.title}
                          </Link>
                        ) : (
                          <p className="font-medium">{t.title}</p>
                        )}
                        <Badge tone={priorityTone(t.priority)}>{lb("Priority", t.priority)}</Badge>
                      </div>
                      {t.instructions && <p className="mt-1 line-clamp-2 text-xs text-ink-muted">{t.instructions}</p>}
                      <p className="mt-1.5 text-[11px] text-ink-faint">
                        {t.assigned_to.name} · {tx("échéance", "الأجل")} {fmtDate(t.due_date, lang)}
                      </p>
                      {(role === "ADMIN_DG" || role === "AGENT_AFI") && (
                        <Select
                          className="mt-2 h-8 w-full text-xs"
                          value={t.status}
                          aria-label={tx("Statut", "الحالة")}
                          onChange={(e) => void move(t, e.target.value as TaskStatus)}
                        >
                          {STATUSES.map((x) => (
                            <option key={x} value={x}>
                              {lb("TaskStatus", x)}
                            </option>
                          ))}
                        </Select>
                      )}
                    </article>
                  );
                })}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}

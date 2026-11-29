"use client";
// Declaration form (submit or complement): description + attachments (name + reference of the document).
// MAJED stores the reference of each document; the AI only sees these names, never the files.
import { useState } from "react";
import Button from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icons";
import { Input, Textarea } from "@/components/ui/Input";
import { Field, FormError } from "@/components/ui/Kit";
import { errorText, post } from "@/lib/api";
import { useTx } from "@/lib/labels";

type Att = { name: string; ref: string };

export default function DeclarationForm({ path, milestoneId, onDone, submitLabel }: { path: string; milestoneId?: number; onDone: () => void; submitLabel?: string }) {
  const tx = useTx();
  const [description, setDescription] = useState("");
  const [atts, setAtts] = useState<Att[]>([{ name: "", ref: "" }]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const attachments = atts.filter((a) => a.name.trim()).map((a) => ({ name: a.name.trim(), ref: a.ref.trim() || null }));
      await post(path, { ...(milestoneId ? { milestone_id: milestoneId } : {}), description, attachments });
      onDone();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-3">
      <Field label={tx("Ce qui a été fait", "ما تم إنجازه")} hint={tx("Une déclaration ne clôt pas le jalon : seule l'approbation du Super Admin le fait.", "التصريح لا يختم المرحلة: فقط مصادقة المشرف العام.")}>
        <Textarea rows={4} required minLength={5} value={description} onChange={(e) => setDescription(e.target.value)} />
      </Field>
      <div className="space-y-2">
        <p className="text-sm font-medium">{tx("Pièces jointes (nom + référence)", "المرفقات (الاسم + المرجع)")}</p>
        {atts.map((a, i) => (
          <div key={i} className="flex gap-2">
            <Input placeholder={tx("PV de réception provisoire", "محضر الاستلام الوقتي")} value={a.name} onChange={(e) => setAtts(atts.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
            <Input placeholder={tx("Réf. / n° courrier", "المرجع")} value={a.ref} onChange={(e) => setAtts(atts.map((x, j) => (j === i ? { ...x, ref: e.target.value } : x)))} />
            <Button variant="ghost" size="icon" aria-label={tx("Retirer", "حذف")} onClick={() => setAtts(atts.filter((_, j) => j !== i))} disabled={atts.length === 1}>
              <Icon name="x" />
            </Button>
          </div>
        ))}
        <Button variant="ghost" size="sm" onClick={() => setAtts([...atts, { name: "", ref: "" }])}>
          <Icon name="plus" size={14} /> {tx("Ajouter une pièce", "إضافة مرفق")}
        </Button>
      </div>
      <FormError message={error} />
      <Button type="submit" loading={busy}>
        {submitLabel ?? tx("Soumettre la déclaration", "تقديم التصريح")}
      </Button>
    </form>
  );
}

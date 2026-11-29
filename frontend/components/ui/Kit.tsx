"use client";
// Small shared pieces for the MAJED pages: page title, field, select, pager, dialog, KPI tile, load wrapper.
import { useEffect, useRef, type ReactNode, type SelectHTMLAttributes } from "react";
import Button from "./Button";
import { Icon, type IconName } from "./Icons";
import { EmptyState, ErrorState, LoadingState } from "./States";
import { useTx } from "@/lib/labels";
import { cn } from "@/lib/cn";

export function PageTitle({ title, subtitle, action }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-xl font-bold text-ink">{title}</h1>
        {subtitle && <p className="mt-0.5 text-sm text-ink-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function Field({ label, children, hint, className }: { label: string; children: ReactNode; hint?: string; className?: string }) {
  return (
    <label className={cn("flex flex-col gap-1 text-sm", className)}>
      <span className="font-medium text-ink">{label}</span>
      {children}
      {hint && <span className="text-xs text-ink-faint">{hint}</span>}
    </label>
  );
}

export function Select({ className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "h-10 rounded-md border border-line bg-surface px-3 text-sm text-ink focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20",
        className,
      )}
      {...rest}
    >
      {children}
    </select>
  );
}

export function Pager({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const tx = useTx();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="flex items-center justify-end gap-2 px-4 py-3 text-sm text-ink-muted">
      <Button variant="ghost" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        {tx("Précédent", "السابق")}
      </Button>
      <span>
        {page} / {pages} · {total}
      </span>
      <Button variant="ghost" size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        {tx("Suivant", "التالي")}
      </Button>
    </div>
  );
}

/** Loading / error / empty wrapper for one API call. */
export function Load<T>({
  data,
  error,
  loading,
  reload,
  empty,
  children,
}: {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload?: () => void;
  empty?: (d: T) => boolean;
  children: (d: T) => ReactNode;
}) {
  const tx = useTx();
  if (loading && !data) return <LoadingState label={tx("Chargement…", "جارٍ التحميل…")} />;
  if (error && !data)
    return (
      <ErrorState
        title={error}
        description={tx("Réessayez dans un instant.", "أعد المحاولة بعد قليل.")}
        action={reload && <Button size="sm" variant="secondary" onClick={reload}>{tx("Réessayer", "إعادة المحاولة")}</Button>}
        className="m-4"
      />
    );
  if (!data) return null;
  if (empty?.(data)) return <EmptyState title={tx("Aucune donnée", "لا توجد معطيات")} />;
  return <>{children(data)}</>;
}

export function Kpi({ label, value, icon, tone = "brand", hint }: { label: string; value: ReactNode; icon: IconName; tone?: "brand" | "danger" | "warning" | "success"; hint?: string }) {
  const tones = {
    brand: "bg-brand-50 text-brand-700",
    danger: "bg-danger-soft text-danger",
    warning: "bg-warning-soft text-warning",
    success: "bg-success-soft text-success",
  };
  return (
    <div className="flex items-center gap-3 rounded-lg border border-line bg-surface p-4 shadow-[var(--shadow-panel)]">
      <span className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-md", tones[tone])}>
        <Icon name={icon} />
      </span>
      <div className="min-w-0">
        <p className="text-2xl font-bold leading-none text-ink">{value}</p>
        <p className="mt-1 truncate text-xs text-ink-muted">{label}</p>
        {hint && <p className="truncate text-[11px] text-ink-faint">{hint}</p>}
      </div>
    </div>
  );
}

/** Modal dialog (native <dialog>: focus trap + Esc for free). */
export function Dialog({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      className="m-auto w-[min(520px,calc(100vw-2rem))] rounded-lg border border-line bg-surface p-0 text-ink shadow-[var(--shadow-pop)] backdrop:bg-ink/30"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 className="text-sm font-semibold">{title}</h2>
        <button type="button" onClick={onClose} className="rounded p-1 text-ink-muted hover:bg-subtle" aria-label="Fermer">
          <Icon name="x" size={16} />
        </button>
      </div>
      <div className="p-4">{open && children}</div>
    </dialog>
  );
}

export function Th({ children, className }: { children?: ReactNode; className?: string }) {
  return <th className={cn("px-3 py-2 text-start text-xs font-semibold text-ink-muted", className)}>{children}</th>;
}
export function Td({ children, className }: { children?: ReactNode; className?: string }) {
  return <td className={cn("px-3 py-2.5 align-top text-sm", className)}>{children}</td>;
}
export function Table({ children }: { children: ReactNode }) {
  return (
    <div className="dz-scroll overflow-x-auto">
      <table className="w-full border-collapse [&_tbody_tr]:border-t [&_tbody_tr]:border-line [&_tbody_tr:hover]:bg-canvas">
        {children}
      </table>
    </div>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
      {message}
    </p>
  );
}

export function Notice({ tone = "warning", children }: { tone?: "warning" | "brand"; children: ReactNode }) {
  return (
    <div
      className={cn(
        "flex gap-2 rounded-md border px-3 py-2 text-sm",
        tone === "warning" ? "border-warning/40 bg-warning-soft text-warning" : "border-brand-200 bg-brand-50 text-brand-700",
      )}
    >
      <Icon name={tone === "warning" ? "alert" : "sparkle"} className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

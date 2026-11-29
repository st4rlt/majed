import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import Spinner from "./Spinner";
import { t } from "@/lib/i18n";

/** Centered message for empty panels. */
export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-2 p-6 text-center", className)}>
      {icon && <div className="mb-1 text-brand-500">{icon}</div>}
      <p className="text-sm font-semibold text-ink">{title}</p>
      {description && <p className="max-w-xs text-sm text-ink-muted">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function LoadingState({ label = "Chargement…", className }: { label?: string; className?: string }) {
  return (
    <div className={cn("flex items-center justify-center gap-2 p-6 text-sm text-ink-muted", className)}>
      <Spinner size="sm" /> {label}
    </div>
  );
}

/** Friendly error. Never pass raw error text or stack traces here. */
export function ErrorState({
  title = t("common.error"),
  description = t("common.tryLater"),
  action,
  className,
}: {
  title?: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn("rounded-md border border-danger/30 bg-danger-soft px-4 py-3 text-sm", className)}
    >
      <p className="font-semibold text-danger">{title}</p>
      <p className="mt-0.5 text-ink-muted">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-subtle", className)} />;
}

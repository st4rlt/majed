"use client";

import { useEffect } from "react";
import { LANGS, restoreLang, useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/cn";

/** Top bar: AFI logo, MAJED name, language switch. Role menu and account come in step F1. */
export default function AppHeader() {
  const t = useT();
  const { lang, setLang } = useLang();
  useEffect(() => restoreLang(), []);

  return (
    <header className="border-b border-line bg-surface">
      <div className="flex h-16 items-center gap-3 px-4">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/afi-logo.png" alt={t("app.logoAlt")} className="h-11 w-auto" />
        <div className="min-w-0">
          <p className="text-lg font-bold leading-tight text-brand-700">{t("app.name")}</p>
          <p className="truncate text-xs text-ink-muted">{t("app.subtitle")}</p>
        </div>
        <div className="ms-auto flex gap-1" role="group" aria-label="Langue">
          {LANGS.map((l) => (
            <button
              key={l.code}
              type="button"
              onClick={() => setLang(l.code)}
              aria-pressed={lang === l.code}
              title={l.name}
              className={cn(
                "rounded-md px-2 py-1 text-sm",
                lang === l.code ? "bg-brand-700 text-white" : "text-ink-muted hover:bg-subtle",
              )}
            >
              {l.label}
            </button>
          ))}
        </div>
      </div>
      <div className="dz-afi-strip" />
    </header>
  );
}

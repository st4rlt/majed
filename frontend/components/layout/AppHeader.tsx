"use client";

import { useEffect } from "react";
import { Icon } from "@/components/ui/Icons";
import { useAuth } from "@/lib/auth";
import { LANGS, restoreLang, useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/cn";

/** Top bar: AFI logo, MAJED name, language switch, account (name, role, logout). */
export default function AppHeader() {
  const t = useT();
  const { lang, setLang } = useLang();
  const me = useAuth((s) => s.me);
  const logout = useAuth((s) => s.logout);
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
        <div className="ms-auto flex items-center gap-3">
          <div className="flex gap-1" role="group" aria-label="Langue">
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
          {me && (
            <div className="flex items-center gap-2 border-s border-line ps-3">
              <span className="hidden h-8 w-8 items-center justify-center rounded-full bg-brand-50 text-brand-700 sm:flex">
                <Icon name="user" size={16} />
              </span>
              <div className="hidden min-w-0 leading-tight sm:block">
                <p className="truncate text-sm font-medium">{me.name}</p>
                <p className="text-[11px] text-ink-muted">{t(`role.${me.role}`)}</p>
              </div>
              <button
                type="button"
                onClick={logout}
                className="rounded-md p-2 text-ink-muted hover:bg-subtle hover:text-ink"
                title={t("auth.logout")}
                aria-label={t("auth.logout")}
              >
                <Icon name="logout" />
              </button>
            </div>
          )}
        </div>
      </div>
      <div className="dz-afi-strip" />
    </header>
  );
}

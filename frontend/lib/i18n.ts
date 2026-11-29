// Interface languages: French (default) and Arabic (right-to-left). MAJED's chat answers follow the user's language.
"use client";

import { useCallback } from "react";
import { create } from "zustand";

export type Lang = "fr" | "ar";
export const LANGS: { code: Lang; label: string; name: string }[] = [
  { code: "fr", label: "FR", name: "Français" },
  { code: "ar", label: "ع", name: "العربية" },
];

const KEY = "majed.lang";

const fr = {
  "app.name": "MAJED",
  "app.subtitle": "Pilotage des marchés et projets AFI",
  "app.logoAlt": "AFI — Agence Foncière Industrielle",
  "common.error": "Une erreur est survenue",
  "common.tryLater": "Réessayez dans un instant.",
  "common.loading": "Chargement…",
  "common.empty": "Aucune donnée",
  "common.retry": "Réessayer",
  "auth.login": "Se connecter",
  "auth.logout": "Se déconnecter",
  "auth.email": "E-mail",
  "auth.password": "Mot de passe",
  "role.SUPER_ADMIN": "Super Admin",
  "role.ADMIN_DG": "Admin Expert DG",
  "role.AGENT_AFI": "Agent AFI",
  "nav.dashboard": "Tableau de bord",
  "nav.tenders": "Appels d'offres",
  "nav.projects": "Projets",
  "nav.declarations": "Déclarations",
  "nav.tasks": "Tâches",
  "nav.alerts": "Alertes",
  "nav.knowledge": "Base de connaissances",
  "nav.chat": "Chat MAJED",
  "nav.audit": "Historique",
  "label.VALIDE": "Validé",
  "label.DECLARE_NON_VALIDE": "Déclaré, non validé",
  "label.RECOMMANDATION_IA": "Recommandation IA — projet à valider",
} as const;

export type TKey = keyof typeof fr;

const ar: Record<TKey, string> = {
  "app.name": "ماجد",
  "app.subtitle": "متابعة الصفقات والمشاريع بالوكالة العقارية الصناعية",
  "app.logoAlt": "الوكالة العقارية الصناعية",
  "common.error": "حدث خطأ",
  "common.tryLater": "يرجى المحاولة بعد قليل.",
  "common.loading": "جارٍ التحميل…",
  "common.empty": "لا توجد معطيات",
  "common.retry": "إعادة المحاولة",
  "auth.login": "تسجيل الدخول",
  "auth.logout": "تسجيل الخروج",
  "auth.email": "البريد الإلكتروني",
  "auth.password": "كلمة العبور",
  "role.SUPER_ADMIN": "المشرف العام",
  "role.ADMIN_DG": "خبير الإدارة العامة",
  "role.AGENT_AFI": "عون الوكالة",
  "nav.dashboard": "لوحة القيادة",
  "nav.tenders": "طلبات العروض",
  "nav.projects": "المشاريع",
  "nav.declarations": "التصاريح",
  "nav.tasks": "المهام",
  "nav.alerts": "التنبيهات",
  "nav.knowledge": "قاعدة المعارف",
  "nav.chat": "محادثة ماجد",
  "nav.audit": "السجل",
  "label.VALIDE": "مصادق عليه",
  "label.DECLARE_NON_VALIDE": "مصرّح به، غير مصادق عليه",
  "label.RECOMMANDATION_IA": "توصية الذكاء الاصطناعي — مشروع للمصادقة",
};

const DICTS: Record<Lang, Record<TKey, string>> = { fr, ar };

export function translate(lang: Lang, key: TKey, vars?: Record<string, string | number>): string {
  let s = DICTS[lang][key] ?? fr[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
  return s;
}

export const useLang = create<{ lang: Lang; setLang: (l: Lang) => void }>((set) => ({
  lang: "fr",
  setLang: (lang) => {
    set({ lang });
    try {
      localStorage.setItem(KEY, lang);
    } catch {}
    if (typeof document !== "undefined") {
      document.documentElement.lang = lang;
      document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    }
  },
}));

export function restoreLang() {
  try {
    const saved = localStorage.getItem(KEY);
    if (saved === "fr" || saved === "ar") useLang.getState().setLang(saved);
  } catch {}
}

export const t = (key: TKey, vars?: Record<string, string | number>) => translate(useLang.getState().lang, key, vars);

export function useT() {
  const lang = useLang((s) => s.lang);
  return useCallback((key: TKey, vars?: Record<string, string | number>) => translate(lang, key, vars), [lang]);
}

"use client";
// Display labels for contract enums (fr / ar) and formatting helpers.
import { useCallback } from "react";
import type { Tone } from "@/components/ui/Badge";
import { useLang, type Lang } from "./i18n";

type Pair = [fr: string, ar: string];

const L: Record<string, Record<string, Pair>> = {
  AoStage: {
    PLAN: ["Au plan", "بالمخطط"],
    PUBLICATION: ["Publication", "الإعلان"],
    OUVERTURE: ["Ouverture", "فتح العروض"],
    EVALUATION: ["Évaluation", "التقييم"],
    CONTROLE_CM: ["Commission des marchés", "لجنة الصفقات"],
    CONSEIL_ADMIN: ["Conseil d'administration", "مجلس الإدارة"],
    ATTRIBUE: ["Attribué", "مسند"],
    CONTRAT_SIGNE: ["Contrat signé", "عقد ممضى"],
    INFRUCTUEUX: ["Infructueux", "غير مثمر"],
  },
  TenderNature: {
    NORMALE: ["Normale", "عادية"],
    SIMPLIFIEE: ["Simplifiée", "مبسطة"],
    CADRE: ["Cadre", "إطارية"],
    INCONNUE: ["Non précisée", "غير محددة"],
  },
  MarketKind: { TRAVAUX: ["Travaux", "أشغال"], ETUDES: ["Études", "دراسات"], FOURNITURES: ["Fournitures", "تزويد"] },
  ProjectType: { ENTREPRENEUR: ["Entrepreneur", "مقاول"], INVESTISSEUR: ["Investisseur", "مستثمر"] },
  ProjectStatus: {
    EN_ATTENTE_CONTRAT: ["En attente du contrat", "في انتظار العقد"],
    EN_COURS: ["En cours", "بصدد الإنجاز"],
    SUSPENDU: ["Suspendu", "معلّق"],
    RECEPTION_PROVISOIRE: ["Réception provisoire", "استلام وقتي"],
    CLOTURE: ["Clôturé", "مختوم"],
  },
  LotStatus: {
    EN_COURS: ["En cours", "بصدد الإجراء"],
    ATTRIBUE_ATTENTE_CONTRAT: ["Attribué, contrat en attente", "مسند، العقد منتظر"],
    INFRUCTUEUX: ["Infructueux", "غير مثمر"],
    CONTRAT_SIGNE: ["Contrat signé", "عقد ممضى"],
  },
  DeclarationStatus: {
    SUBMITTED: ["Soumise", "مقدّم"],
    UNDER_REVIEW: ["En vérification", "بصدد التثبت"],
    NEEDS_MORE_INFORMATION: ["Complément demandé", "مطلوب استكمال"],
    REJECTED: ["Rejetée", "مرفوض"],
    VERIFIED: ["Vérifiée par l'agent", "تم التثبت"],
    PENDING_SUPER_ADMIN_APPROVAL: ["En attente du Super Admin", "في انتظار المشرف العام"],
    APPROVED: ["Approuvée", "مصادق عليه"],
    PUBLISHED: ["Publiée", "منشور"],
  },
  ReportVerdict: {
    VERIFIED: ["Vérifiée", "تم التثبت"],
    NEEDS_MORE_INFORMATION: ["Complément nécessaire", "يلزم استكمال"],
    REJECTED: ["À rejeter", "للرفض"],
  },
  DecisionKind: { APPROVE: ["Approuver", "مصادقة"], REJECT: ["Rejeter", "رفض"], MORE_INFO: ["Demander un complément", "طلب استكمال"] },
  TaskStatus: { TODO: ["À faire", "للإنجاز"], IN_PROGRESS: ["En cours", "بصدد الإنجاز"], DONE: ["Terminée", "منجزة"], BLOCKED: ["Bloquée", "معطلة"] },
  Priority: { LOW: ["Basse", "منخفضة"], MEDIUM: ["Moyenne", "متوسطة"], HIGH: ["Haute", "مرتفعة"], URGENT: ["Urgente", "عاجلة"] },
  AlertLevel: { T_MINUS_5: ["T-5 · bientôt", "قبل 5 أيام"], T: ["T · échéance", "يوم الأجل"], T_PLUS_5: ["T+5 · en retard", "تأخير 5 أيام"] },
  AlertStatus: { OPEN: ["Ouverte", "مفتوح"], ACKNOWLEDGED: ["Prise en compte", "تم الاطلاع"], CLOSED: ["Fermée", "مغلق"] },
  DeadlineCategory: {
    REGLEMENTAIRE: ["Réglementaire (décret)", "ترتيبي (الأمر)"],
    INTERNE_AFI: ["Interne AFI (non légal)", "داخلي بالوكالة (غير قانوني)"],
    CONTRACTUEL: ["Contractuel", "تعاقدي"],
    INDICATIF: ["Indicatif (rappel)", "تذكير"],
  },
  DayUnit: { CALENDAR: ["jours calendaires", "أيام تقويمية"], WORKING: ["jours ouvrables", "أيام عمل"] },
  SourceRank: {
    REGLEMENTAIRE: ["Réglementaire", "ترتيبي"],
    DOCTRINE_ONMP: ["Guide ONMP", "دليل المرصد"],
    INTERNE_AFI: ["Interne AFI", "داخلي"],
    CONTRACTUEL: ["Contractuel", "تعاقدي"],
  },
  SourceStatus: {
    EN_VIGUEUR: ["En vigueur", "ساري"],
    MODIFIE: ["Modifié", "منقح"],
    ABROGE: ["Abrogé", "ملغى"],
    PROJET: ["Projet", "مشروع"],
    NON_CONFIRME: ["Version à confirmer", "صيغة للتأكيد"],
  },
  PublishStatus: {
    DRAFT: ["Brouillon", "مسودة"],
    PENDING_SUPER_ADMIN_APPROVAL: ["À valider", "للمصادقة"],
    PUBLISHED: ["Publié", "منشور"],
    REJECTED: ["Rejeté", "مرفوض"],
  },
  MilestoneStatus: { OPEN: ["Ouvert", "مفتوح"], DONE: ["Clos", "منجز"] },
  ThresholdNature: {
    TRAVAUX: ["Travaux", "أشغال"],
    ETUDES_INFO: ["Études informatiques", "دراسات إعلامية"],
    FOURNITURES_INFO: ["Fournitures informatiques", "تزويد إعلامي"],
    FOURNITURES: ["Fournitures et services", "تزويد وخدمات"],
    ETUDES: ["Études", "دراسات"],
  },
  Role: { SUPER_ADMIN: ["Super Admin", "المشرف العام"], ADMIN_DG: ["Admin Expert DG", "خبير الإدارة العامة"], AGENT_AFI: ["Agent AFI", "عون الوكالة"] },
};

export type EnumName = keyof typeof L;

export function label(lang: Lang, kind: string, value: string | null | undefined): string {
  if (!value) return "—";
  const p = L[kind]?.[value];
  return p ? p[lang === "ar" ? 1 : 0] : value;
}

/** (kind, value) -> label in the current language. */
export function useLabel() {
  const lang = useLang((s) => s.lang);
  return useCallback((kind: string, value: string | null | undefined) => label(lang, kind, value), [lang]);
}

/** Inline bilingual text: tx("Bonjour", "مرحبا"). */
export function useTx() {
  const lang = useLang((s) => s.lang);
  return useCallback((fr: string, ar: string) => (lang === "ar" ? ar : fr), [lang]);
}

// ---------- tones ----------
export const stageTone = (s: string): Tone =>
  s === "ATTRIBUE" || s === "CONTRAT_SIGNE" ? "success" : s === "INFRUCTUEUX" ? "danger" : s === "PLAN" ? "neutral" : "brand";
export const levelTone = (l: string): Tone => (l === "T_PLUS_5" ? "danger" : l === "T" ? "warning" : "brand");
export const categoryTone = (c: string | null | undefined): Tone =>
  c === "REGLEMENTAIRE" ? "brand" : c === "INTERNE_AFI" ? "warning" : c === "CONTRACTUEL" ? "success" : "neutral";
export const declTone = (s: string): Tone =>
  s === "APPROVED" || s === "PUBLISHED"
    ? "success"
    : s === "REJECTED"
      ? "danger"
      : s === "NEEDS_MORE_INFORMATION"
        ? "warning"
        : "brand";
export const priorityTone = (p: string): Tone => (p === "URGENT" ? "danger" : p === "HIGH" ? "warning" : "neutral");
export const answerTone = (l: string): Tone => (l === "VALIDE" ? "success" : l === "RECOMMANDATION_IA" ? "warning" : "brand");

// ---------- formatting ----------
export function fmtDate(v: string | null | undefined, lang: Lang = "fr"): string {
  if (!v) return "—";
  const d = new Date(v.length === 10 ? `${v}T00:00:00` : v);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleDateString(lang === "ar" ? "ar-TN" : "fr-TN", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export function fmtDateTime(v: string | null | undefined, lang: Lang = "fr"): string {
  if (!v) return "—";
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleString(lang === "ar" ? "ar-TN" : "fr-TN", { dateStyle: "short", timeStyle: "short" });
}

export function fmtMoney(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `${v.toLocaleString("fr-TN", { minimumFractionDigits: 3, maximumFractionDigits: 3 })} DT`;
}

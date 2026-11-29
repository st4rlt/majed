"use client";
// Dashboard hub: the 3D robot in the middle, the five main spaces in big tiles around it (a ring on wide
// screens, a grid on small ones). The robot looks at the tile under the mouse and presents it.
import Link from "next/link";
import type { CSSProperties } from "react";
import Bot from "@/components/bot/Bot";
import { Icon, type IconName } from "@/components/ui/Icons";
import { useAuth } from "@/lib/auth";
import { useBot } from "@/lib/botStore";
import { useLang } from "@/lib/i18n";
import { useTx } from "@/lib/labels";
import type { DashboardSummary, Task } from "@/lib/shapes";
import type { Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { cn } from "@/lib/cn";

interface Tile {
  href: string;
  icon: IconName;
  title: string;
  value: number | null;
  sub: string;
  say: string;
  angle: number; // position on the ring (degrees, 0 = right, -90 = top)
  tone: string;
}

// ellipse radii of the ring (px), sized for the 940 x 540 stage
const RX = 340;
const RY = 205;

export default function Hub() {
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  const me = useAuth((s) => s.me)!;
  const { mood, bubble, say } = useBot();
  const sum = useApi<DashboardSummary>("/dashboard/summary");
  const tasks = useApi<Page<Task>>("/tasks?page_size=200");
  const projects = useApi<Page<unknown>>("/projects?page_size=1");

  const s = sum.data;
  const launched = s ? Object.entries(s.tenders_by_stage).reduce((n, [k, v]) => n + (k === "PLAN" ? 0 : v), 0) : null;
  const alerts = s ? s.alerts.T_MINUS_5 + s.alerts.T + s.alerts.T_PLUS_5 : null;
  const openTasks = tasks.data ? tasks.data.items.filter((t) => t.status !== "DONE").length : null;

  const tiles: Tile[] = [
    {
      href: "#overview",
      icon: "dashboard",
      title: tx("Tableau de bord", "لوحة القيادة"),
      value: alerts,
      sub: tx("alertes ouvertes", "تنبيهات مفتوحة"),
      say: tx("Les chiffres clés et les alertes du jour, juste en dessous.", "الأرقام الأساسية وتنبيهات اليوم في الأسفل."),
      angle: -90,
      tone: "bg-brand-700 text-white",
    },
    {
      href: "/declarations",
      icon: "clipboard",
      title: tx("Déclarations", "التصاريح"),
      value: s?.pending_declarations ?? null,
      sub: tx(`en cours · ${s?.pending_approvals ?? 0} à approuver`, `بصدد المعالجة · ${s?.pending_approvals ?? 0} للمصادقة`),
      say: tx("Déclarer, vérifier, puis le Super Admin décide.", "تصريح، تثبت، ثم يقرر المشرف العام."),
      angle: -18,
      tone: "bg-warning-soft text-warning",
    },
    {
      href: "/tasks",
      icon: "check",
      title: me.role === "AGENT_AFI" ? tx("Mes tâches", "مهامي") : tx("Tâches", "المهام"),
      value: openTasks,
      sub: tx("à traiter", "للإنجاز"),
      say: tx("Les tâches confiées par la Direction générale.", "المهام المسندة من الإدارة العامة."),
      angle: 54,
      tone: "bg-success-soft text-success",
    },
    {
      href: "/projects",
      icon: "factory",
      title: tx("Projets", "المشاريع"),
      value: projects.data?.total ?? null,
      sub: s ? tx(`${s.late_milestones} jalon(s) en retard`, `${s.late_milestones} مرحلة متأخرة`) : "",
      say: tx("Entrepreneurs et investisseurs : étapes et délais.", "المقاولون والمستثمرون: المراحل والآجال."),
      angle: 126,
      tone: "bg-accent-soft text-accent",
    },
    {
      href: "/tenders",
      icon: "folder",
      title: tx("Appels d'offres", "طلبات العروض"),
      value: launched,
      sub: s ? tx(`lancés · ${s.tenders_in_plan_not_launched} au plan`, `معلنة · ${s.tenders_in_plan_not_launched} بالمخطط`) : "",
      say: tx("Le plan annuel et le suivi de chaque appel d'offres.", "المخطط السنوي ومتابعة كل طلب عروض."),
      angle: 198,
      tone: "bg-brand-50 text-brand-700",
    },
  ];

  const ringPos = (a: number): CSSProperties => {
    const r = (a * Math.PI) / 180;
    const x = Math.cos(r) * RX * (lang === "ar" ? -1 : 1);
    return { left: `calc(50% + ${x}px)`, top: `calc(50% + ${Math.sin(r) * RY}px)` };
  };

  const card = (t: Tile, ring: boolean) => (
    <Link
      key={t.href}
      href={t.href}
      onPointerEnter={() => say(t.say, 2500)}
      onFocus={() => say(t.say, 2500)}
      onClick={(e) => {
        if (t.href.startsWith("#")) {
          e.preventDefault();
          document.getElementById(t.href.slice(1))?.scrollIntoView({ behavior: "smooth" });
        }
      }}
      style={ring ? ringPos(t.angle) : undefined}
      className={cn(
        "group flex items-center gap-4 rounded-2xl border border-line bg-surface p-5 shadow-[var(--shadow-panel)] transition",
        "hover:border-brand-500 hover:shadow-[var(--shadow-pop)] focus-visible:border-brand-500",
        ring ? "absolute w-[250px] -translate-x-1/2 -translate-y-1/2 hover:scale-[1.03] rtl:translate-x-1/2" : "hover:-translate-y-0.5",
      )}
    >
      <span className={cn("flex h-14 w-14 shrink-0 items-center justify-center rounded-xl", t.tone)}>
        <Icon name={t.icon} size={28} />
      </span>
      <span className="min-w-0">
        <span className="block text-lg font-bold leading-tight text-ink group-hover:text-brand-700">{t.title}</span>
        <span className="mt-1 flex items-baseline gap-1.5">
          <span className="text-2xl font-bold text-ink">{t.value ?? "—"}</span>
          <span className="truncate text-xs text-ink-muted">{t.sub}</span>
        </span>
      </span>
    </Link>
  );

  const robot = (size: number) => (
    <Bot
      mood={mood}
      size={size}
      bubble={bubble}
      title={tx("MAJED — posez-moi une question en bas", "ماجد — اسألني في الأسفل")}
      onClick={() => {
        say(tx("Posez-moi votre question dans la barre en bas !", "اكتب سؤالك في الشريط بالأسفل!"), 2500);
        document.getElementById("majed-chat-input")?.focus();
      }}
    />
  );

  return (
    <section aria-label={tx("Accès rapide", "النفاذ السريع")} className="mb-8">
      <p className="mb-2 text-center text-sm text-ink-muted">
        {tx(`Bonjour ${me.name} — que voulez-vous suivre aujourd'hui ?`, `مرحبا ${me.name} — ماذا تريد أن تتابع اليوم؟`)}
      </p>

      {/* wide screens: ring around the robot */}
      <div className="relative mx-auto hidden h-[540px] max-w-[940px] xl:block">
        <svg className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden>
          <ellipse cx="50%" cy="50%" rx={RX} ry={RY} fill="none" stroke="var(--color-brand-200)" strokeDasharray="4 8" strokeWidth="1.5" />
          <ellipse cx="50%" cy="50%" rx={RX * 0.45} ry={RY * 0.45} fill="var(--color-brand-50)" />
        </svg>
        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">{robot(280)}</div>
        {tiles.map((t) => card(t, true))}
      </div>

      {/* small screens: robot on top, tiles in a grid */}
      <div className="xl:hidden">
        <div className="flex justify-center pt-10">{robot(200)}</div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{tiles.map((t) => card(t, false))}</div>
      </div>
    </section>
  );
}

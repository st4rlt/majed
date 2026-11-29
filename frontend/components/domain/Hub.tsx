"use client";
// Dashboard hub (no sidebar on this page): the 3D robot in the middle and every link of the app around it
// (same list and roles as the sidebar). Ring on wide screens, grid on small ones. Works in RTL: positions
// use physical `left` and mirror the ring, so the tiles never slide over the robot.
import Link from "next/link";
import type { CSSProperties } from "react";
import Bot from "@/components/bot/Bot";
import { NAV } from "@/components/layout/AppShell";
import { Icon } from "@/components/ui/Icons";
import { useAuth } from "@/lib/auth";
import { useBot } from "@/lib/botStore";
import { useLang, useT } from "@/lib/i18n";
import { useTx } from "@/lib/labels";
import type { DashboardSummary, Task } from "@/lib/shapes";
import type { Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { cn } from "@/lib/cn";

// ring: ellipse radii (px) for the 1200 x 640 stage, tile width (px)
const RX = 470;
const RY = 245;
const TILE_W = 236;

interface Extra {
  value?: number | null;
  sub: string;
  say: string;
  tone: string;
}

export default function Hub() {
  const t = useT();
  const tx = useTx();
  const lang = useLang((s) => s.lang);
  const me = useAuth((s) => s.me)!;
  const { mood, bubble, say } = useBot();
  const sum = useApi<DashboardSummary>("/dashboard/summary");
  const tasks = useApi<Page<Task>>("/tasks?page_size=200");
  const projects = useApi<Page<unknown>>("/projects?page_size=1");
  const sources = useApi<Page<unknown>>("/kb/sources?page_size=1");

  const s = sum.data;
  const launched = s ? Object.entries(s.tenders_by_stage).reduce((n, [k, v]) => n + (k === "PLAN" ? 0 : v), 0) : null;
  const alerts = s ? s.alerts.T_MINUS_5 + s.alerts.T + s.alerts.T_PLUS_5 : null;
  const openTasks = tasks.data ? tasks.data.items.filter((x) => x.status !== "DONE").length : null;

  const extra: Record<string, Extra> = {
    "/dashboard": {
      value: s?.late_milestones ?? null,
      sub: tx("jalons en retard", "مراحل متأخرة"),
      say: tx("La vue d'ensemble est juste en dessous.", "النظرة العامة في الأسفل."),
      tone: "bg-brand-700 text-white",
    },
    "/tenders": {
      value: launched,
      sub: s ? tx(`lancés · ${s.tenders_in_plan_not_launched} au plan`, `معلنة · ${s.tenders_in_plan_not_launched} بالمخطط`) : "",
      say: tx("Le plan annuel et le suivi de chaque appel d'offres.", "المخطط السنوي ومتابعة كل طلب عروض."),
      tone: "bg-brand-50 text-brand-700",
    },
    "/projects": {
      value: projects.data?.total ?? null,
      sub: tx("entrepreneurs et investisseurs", "مقاولون ومستثمرون"),
      say: tx("Les étapes et délais de chaque projet.", "مراحل وآجال كل مشروع."),
      tone: "bg-accent-soft text-accent",
    },
    "/declarations": {
      value: s?.pending_declarations ?? null,
      sub: tx(`en cours · ${s?.pending_approvals ?? 0} à approuver`, `جارية · ${s?.pending_approvals ?? 0} للمصادقة`),
      say: tx("Déclarer, vérifier, puis le Super Admin décide.", "تصريح، تثبت، ثم يقرر المشرف العام."),
      tone: "bg-warning-soft text-warning",
    },
    "/tasks": {
      value: openTasks,
      sub: tx("à traiter", "للإنجاز"),
      say: tx("Les tâches confiées par la Direction générale.", "المهام المسندة من الإدارة العامة."),
      tone: "bg-success-soft text-success",
    },
    "/alerts": {
      value: alerts,
      sub: s ? tx(`ouvertes · ${s.alerts.T_PLUS_5} en retard`, `مفتوحة · ${s.alerts.T_PLUS_5} متأخرة`) : "",
      say: tx("T-5, T et T+5 : calculées par le code, pas par l'IA.", "تنبيهات محسوبة آليا وليس بالذكاء الاصطناعي."),
      tone: "bg-danger-soft text-danger",
    },
    "/knowledge": {
      value: sources.data?.total ?? null,
      sub: tx("textes et guides", "نصوص وأدلة"),
      say: tx("Le décret 2014-1039, les guides ONMP et les règles de délai.", "الأمر 1039 وأدلة المرصد وقواعد الآجال."),
      tone: "bg-brand-50 text-brand-700",
    },
    "/chat": {
      sub: tx("plein écran", "ملء الشاشة"),
      say: tx("Ou posez-moi votre question dans la barre en bas.", "أو اكتب سؤالك في الشريط بالأسفل."),
      tone: "bg-brand-50 text-brand-700",
    },
    "/audit": {
      sub: tx("qui a fait quoi, quand", "من فعل ماذا ومتى"),
      say: tx("Chaque modification est tracée.", "كل تغيير مسجل."),
      tone: "bg-subtle text-ink-muted",
    },
  };

  const items = NAV.filter((n) => !n.roles || n.roles.includes(me.role));
  const step = 360 / items.length;

  const ringPos = (i: number): CSSProperties => {
    const a = ((-90 + i * step) * Math.PI) / 180;
    const x = Math.cos(a) * RX * (lang === "ar" ? -1 : 1); // mirrored ring in Arabic
    return { left: `calc(50% + ${x}px)`, top: `calc(50% + ${Math.sin(a) * RY}px)`, width: TILE_W };
  };

  const tile = (n: (typeof items)[number], i: number, ring: boolean) => {
    const e = extra[n.href];
    const overview = n.href === "/dashboard";
    return (
      <Link
        key={n.href}
        href={overview ? "#overview" : n.href}
        onPointerEnter={() => say(e.say, 2500)}
        onFocus={() => say(e.say, 2500)}
        onClick={(ev) => {
          if (overview) {
            ev.preventDefault();
            document.getElementById("overview")?.scrollIntoView({ behavior: "smooth" });
          }
        }}
        style={ring ? ringPos(i) : undefined}
        className={cn(
          "group flex items-center gap-3 rounded-2xl border border-line bg-surface p-4 shadow-[var(--shadow-panel)] transition",
          "hover:border-brand-500 hover:shadow-[var(--shadow-pop)] focus-visible:border-brand-500",
          ring ? "absolute -translate-x-1/2 -translate-y-1/2 hover:scale-[1.04]" : "hover:-translate-y-0.5",
        )}
      >
        <span className={cn("flex h-12 w-12 shrink-0 items-center justify-center rounded-xl", e.tone)}>
          <Icon name={n.icon} size={24} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-base font-bold leading-tight text-ink group-hover:text-brand-700">{t(n.key)}</span>
          <span className="mt-1 flex items-start gap-1.5">
            {e.value !== undefined && <span className="text-xl font-bold leading-none text-ink">{e.value ?? "—"}</span>}
            <span className="line-clamp-2 text-xs leading-snug text-ink-muted">{e.sub}</span>
          </span>
        </span>
      </Link>
    );
  };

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
      <h1 className="text-center text-lg font-semibold text-ink">
        {tx(`Bonjour ${me.name}`, `مرحبا ${me.name}`)}
        <span className="block text-sm font-normal text-ink-muted">{tx("Que voulez-vous suivre aujourd'hui ?", "ماذا تريد أن تتابع اليوم؟")}</span>
      </h1>

      {/* wide screens: every link on a ring around the robot */}
      <div className="relative mx-auto mt-2 hidden h-[640px] max-w-[1200px] xl:block">
        <svg className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden>
          <ellipse cx="50%" cy="50%" rx={RX} ry={RY} fill="none" stroke="var(--color-brand-200)" strokeDasharray="4 8" strokeWidth="1.5" />
          <ellipse cx="50%" cy="50%" rx={190} ry={150} fill="var(--color-brand-50)" />
        </svg>
        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">{robot(300)}</div>
        {items.map((n, i) => tile(n, i, true))}
      </div>

      {/* small screens: robot on top, links in a grid */}
      <div className="xl:hidden">
        <div className="flex justify-center pt-10">{robot(200)}</div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{items.map((n, i) => tile(n, i, false))}</div>
      </div>
    </section>
  );
}

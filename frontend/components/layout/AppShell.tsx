"use client";
// Logged-in layout: header, sidebar by role, page, floating 3D bot + chat drawer.
// Not logged in -> /login. The sidebar only hides links; the server refuses what a role cannot do.
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Fragment, useEffect, type ReactNode } from "react";
import AppHeader from "./AppHeader";
import FloatingBot from "@/components/bot/FloatingBot";
import ChatDrawer from "@/components/chat/ChatDrawer";
import { Icon, type IconName } from "@/components/ui/Icons";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { useAuth } from "@/lib/auth";
import { useT, type TKey } from "@/lib/i18n";
import { useTx } from "@/lib/labels";
import type { Role } from "@/lib/types";
import { cn } from "@/lib/cn";

// Pages by role — same matrix as the server (docs/MAJED_contract.md "Pages by role"):
//   SUPER_ADMIN = decisions + administration, ADMIN_DG = steering, AGENT_AFI = own work.
// `roles`: who may open the page (the server refuses the data to the others).
// `menu`: who sees it in the menu and the hub, when narrower (the Super Admin can still open a project or an
// alert from a declaration under review, but these are not his daily pages).
const SA: Role = "SUPER_ADMIN";
const DG: Role = "ADMIN_DG";
const AG: Role = "AGENT_AFI";
export const NAV: { href: string; key: TKey; icon: IconName; roles?: Role[]; menu?: Role[] }[] = [
  { href: "/dashboard", key: "nav.dashboard", icon: "dashboard" },
  { href: "/tenders", key: "nav.tenders", icon: "folder", roles: [SA, DG] },
  { href: "/projects", key: "nav.projects", icon: "factory", menu: [DG, AG] },
  { href: "/declarations", key: "nav.declarations", icon: "clipboard" },
  { href: "/tasks", key: "nav.tasks", icon: "check", roles: [DG, AG] },
  { href: "/alerts", key: "nav.alerts", icon: "bell", menu: [DG, AG] },
  { href: "/knowledge", key: "nav.knowledge", icon: "scale", roles: [SA] },
  { href: "/chat", key: "nav.chat", icon: "chat" },
  { href: "/audit", key: "nav.audit", icon: "history", roles: [SA] },
];

/** May `role` open `path`? (the server checks every call anyway) */
export function canOpen(path: string, role: Role): boolean {
  const item = NAV.find((n) => path === n.href || path.startsWith(`${n.href}/`));
  return !item?.roles || item.roles.includes(role);
}

/** Menu entries of `role`. */
export function menuFor(role: Role) {
  return NAV.filter((n) => (!n.roles || n.roles.includes(role)) && (!n.menu || n.menu.includes(role)));
}

export default function AppShell({ children }: { children: ReactNode }) {
  const t = useT();
  const tx = useTx();
  const router = useRouter();
  const path = usePathname();
  const { me, ready, restore } = useAuth();

  useEffect(() => {
    void restore();
  }, [restore]);
  useEffect(() => {
    if (ready && !me) router.replace(`/login?next=${encodeURIComponent(path)}`);
  }, [ready, me, router, path]);

  if (!ready || !me) return <LoadingState className="h-full" />;
  const items = menuFor(me.role);
  const hub = path === "/dashboard"; // the dashboard shows every link around the robot: no sidebar there

  return (
    <div className="flex min-h-full flex-col">
      <AppHeader />
      <div className="flex flex-1 flex-col md:flex-row">
        {!hub && (
        <nav
          aria-label="Menu"
          className="dz-scroll flex gap-1 overflow-x-auto border-b border-line bg-surface px-2 py-2 md:w-56 md:flex-col md:overflow-visible md:border-b-0 md:border-e md:py-4"
        >
          {items.map((n) => {
            const active = path === n.href || path.startsWith(`${n.href}/`);
            return (
              <Link
                key={n.href}
                href={n.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex shrink-0 items-center gap-2.5 rounded-md px-3 py-2 text-sm",
                  active ? "bg-brand-700 font-medium text-white" : "text-ink-muted hover:bg-subtle hover:text-ink",
                )}
              >
                <Icon name={n.icon} />
                {t(n.key)}
              </Link>
            );
          })}
        </nav>
        )}
        {/* keyed by user: logging in as someone else rebuilds every page, nothing of the previous user stays */}
        <main key={me.id} className={cn("min-w-0 flex-1 p-4 md:p-6", hub ? "pb-48 md:pb-48" : "pb-40 md:pb-40")}>
          {canOpen(path, me.role) ? (
            children
          ) : (
            <ErrorState
              title={tx("Page non autorisée pour votre rôle", "هذه الصفحة غير متاحة لدورك")}
              description={tx(`Connecté en tant que ${t(`role.${me.role}` as TKey)}.`, `متصل بصفة ${t(`role.${me.role}` as TKey)}.`)}
            />
          )}
        </main>
      </div>
      {path !== "/chat" && !hub && (
        <Fragment key={me.id}>
          <FloatingBot />
          <ChatDrawer />
        </Fragment>
      )}
    </div>
  );
}

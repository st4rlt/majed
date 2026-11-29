"use client";

import { useEffect, useState } from "react";
import AppHeader from "@/components/layout/AppHeader";
import { Icon } from "@/components/ui/Icons";
import { health } from "@/lib/api";
import { API_URL } from "@/lib/config";
import { useT } from "@/lib/i18n";

type Status = "checking" | "up" | "down";

/** Step 0 shell: header + backend status. Login and role pages arrive in step F1. */
export default function Home() {
  const t = useT();
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    health()
      .then(() => setStatus("up"))
      .catch(() => setStatus("down"));
  }, []);

  return (
    <div className="flex min-h-full flex-col">
      <AppHeader />
      <main className="mx-auto w-full max-w-3xl flex-1 p-6">
        <h1 className="text-2xl font-bold text-ink">{t("app.name")}</h1>
        <p className="mt-1 text-ink-muted">{t("app.subtitle")}</p>
        <p className="mt-6 flex items-center gap-2 text-sm" role="status">
          <Icon name={status === "up" ? "check" : status === "down" ? "alert" : "refresh"} />
          {status === "checking" && t("common.loading")}
          {status === "up" && `API : ${API_URL}`}
          {status === "down" && `${t("common.error")} — API : ${API_URL}`}
        </p>
      </main>
    </div>
  );
}

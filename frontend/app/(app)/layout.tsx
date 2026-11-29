import { Suspense } from "react";
import AppShell from "@/components/layout/AppShell";
import { LoadingState } from "@/components/ui/States";

// The shell reads the URL (usePathname) and the stored session: client-only, so it streams in.
export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <Suspense fallback={<LoadingState className="h-full" />}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}

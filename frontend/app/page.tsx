"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { LoadingState } from "@/components/ui/States";

/** Entry: the logged-in layout sends to /login when needed. */
export default function Home() {
  const router = useRouter();
  useEffect(() => router.replace("/dashboard"), [router]);
  return <LoadingState className="h-full" />;
}

"use client";
// Login. The bot watches the e-mail field, hides its eyes while the password is typed, and reacts to the result.
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Bot from "@/components/bot/Bot";
import AppHeader from "@/components/layout/AppHeader";
import Button from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useBot } from "@/lib/botStore";
import { useT } from "@/lib/i18n";
import { useTx } from "@/lib/labels";

function LoginForm() {
  const t = useT();
  const tx = useTx();
  const router = useRouter();
  const params = useSearchParams();
  const { me, ready, restore, login } = useAuth();
  const { mood, bubble, setMood, say } = useBot();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const next = params.get("next");
  const target = next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";

  useEffect(() => {
    void restore();
  }, [restore]);
  useEffect(() => {
    if (ready && me) router.replace(target);
  }, [ready, me, router, target]);
  useEffect(() => {
    say(tx("Bonjour, je suis MAJED. Connectez-vous pour commencer.", "مرحبا، أنا ماجد. سجّل الدخول للبدء."), 0);
    return () => say(null);
  }, [say, tx]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setMood("thinking");
    try {
      const u = await login(email.trim(), password);
      setMood("happy", 1800);
      say(tx(`Bienvenue ${u.name} !`, `مرحبا ${u.name}!`), 1800);
    } catch (err) {
      setError(errorText(err));
      setMood("sad", 2500);
      say(tx("Hmm, ces identifiants ne fonctionnent pas.", "المعرّفات غير صحيحة."), 2500);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-full flex-col">
      <AppHeader />
      <main className="flex flex-1 items-center justify-center p-6">
        <Card className="grid w-full max-w-3xl overflow-hidden md:grid-cols-2">
          <div className="flex flex-col items-center justify-center gap-2 bg-brand-50 p-8 pt-16">
            <Bot mood={mood} size={240} bubble={bubble} onClick={() => say(tx("Hé, ça chatouille !", "هههه!"), 1500)} />
            <p className="text-center text-sm text-ink-muted">
              {tx("Assistant marchés publics de l'AFI — décret 2014-1039", "مساعد الصفقات العمومية — الأمر 1039 لسنة 2014")}
            </p>
          </div>
          <form onSubmit={submit} className="flex flex-col gap-4 p-8">
            <h1 className="text-xl font-bold text-ink">{t("auth.login")}</h1>
            <label className="flex flex-col gap-1 text-sm">
              {t("auth.email")}
              <Input
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                onFocus={() => setMood("listening")}
                onBlur={() => setMood("idle")}
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              {t("auth.password")}
              <Input
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onFocus={() => {
                  setMood("shy");
                  say(tx("Je ne regarde pas !", "لن أنظر!"), 1500);
                }}
                onBlur={() => setMood("idle")}
              />
            </label>
            {error && <ErrorState title={error} description={tx("Vérifiez l'e-mail et le mot de passe.", "تثبت من البريد وكلمة العبور.")} />}
            <Button type="submit" loading={busy} className="justify-center">
              {t("auth.login")}
            </Button>
            <p className="text-xs text-ink-faint">
              {tx(
                "Comptes de démonstration : définis dans le fichier .env du serveur (SEED_*).",
                "حسابات العرض محددة في ملف ‎.env‎ بالخادم.",
              )}
            </p>
          </form>
        </Card>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<LoadingState className="h-full" />}>
      <LoginForm />
    </Suspense>
  );
}

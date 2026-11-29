"use client";
// F4/F5 — full-page MAJED chat with the big 3D bot (looks at the mouse, reacts to the conversation).
import Bot from "@/components/bot/Bot";
import ChatPanel from "@/components/chat/ChatPanel";
import { Card } from "@/components/ui/Card";
import { useBot } from "@/lib/botStore";
import { useTx } from "@/lib/labels";

export default function ChatPage() {
  const tx = useTx();
  const { mood, bubble, say } = useBot();
  const pokes = [
    tx("Je suis là pour les marchés publics !", "أنا هنا للصفقات العمومية!"),
    tx("Je cite toujours l'article et la version.", "أذكر دائما الفصل والصيغة."),
    tx("Je ne valide rien : c'est le Super Admin qui décide.", "لا أصادق على شيء: القرار للمشرف العام."),
  ];
  return (
    <div className="grid h-[calc(100vh-9rem)] gap-4 lg:grid-cols-[280px_1fr]">
      <Card className="hidden flex-col items-center justify-center gap-3 bg-brand-50 p-6 pt-16 lg:flex">
        <Bot mood={mood} size={240} bubble={bubble} onClick={() => say(pokes[Math.floor(Math.random() * pokes.length)], 2500)} />
        <p className="text-center text-sm font-semibold text-brand-700">MAJED</p>
        <p className="text-center text-xs text-ink-muted">
          {tx("Réponses étiquetées : Validé · Déclaré, non validé · Recommandation IA", "إجابات موسومة: مصادق · مصرح غير مصادق · توصية")}
        </p>
      </Card>
      <Card className="min-h-0 overflow-hidden">
        <ChatPanel />
      </Card>
    </div>
  );
}

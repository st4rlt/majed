"use client";
// One MAJED conversation for the tab, shared by the chat drawer and the /chat page. Drives the bot's mood.
import { create } from "zustand";
import { useAuth } from "./auth";
import { useBot } from "./botStore";
import { MAX_HISTORY, MAX_MESSAGE_CHARS } from "./config";
import { useLang } from "./i18n";
import type { ChatErrorCode } from "./sse";
import { streamChat } from "./sse";
import type { AnswerLabel } from "./types";
import type { ChatSource, ChatTurn } from "./shapes";

export interface ChatMsg {
  id: number;
  role: "user" | "assistant";
  content: string;
  labels: AnswerLabel[];
  sources: ChatSource[];
  state: "streaming" | "done" | "error";
}

const ERRORS: Record<ChatErrorCode, [string, string]> = {
  offline: ["Le serveur MAJED ne répond pas. Vérifiez que l'API tourne.", "خادم ماجد لا يستجيب."],
  unauthorized: ["Votre session a expiré : reconnectez-vous.", "انتهت الجلسة: أعد تسجيل الدخول."],
  invalid: ["Message trop long ou vide (500 caractères max).", "رسالة طويلة جدًا أو فارغة."],
  server: ["Le service est momentanément indisponible.", "الخدمة غير متاحة حاليًا."],
  interrupted: ["La réponse a été interrompue. Réessayez.", "انقطعت الإجابة. أعد المحاولة."],
};

interface ChatState {
  messages: ChatMsg[];
  busy: boolean;
  send: (text: string) => Promise<void>;
  stop: () => void;
  clear: () => void;
}

let seq = 0;
let controller: AbortController | null = null;

export const useChat = create<ChatState>((set, get) => ({
  messages: [],
  busy: false,
  stop: () => controller?.abort(),
  clear: () => {
    controller?.abort();
    set({ messages: [], busy: false });
  },
  send: async (raw) => {
    const text = raw.trim().slice(0, MAX_MESSAGE_CHARS);
    if (!text || get().busy) return;
    const bot = useBot.getState();
    const ar = useLang.getState().lang === "ar";
    const history: ChatTurn[] = get()
      .messages.filter((m) => m.state === "done")
      .slice(-MAX_HISTORY)
      .map((m) => ({ role: m.role, content: m.content }));
    const user: ChatMsg = { id: ++seq, role: "user", content: text, labels: [], sources: [], state: "done" };
    const answerId = ++seq;
    set((s) => ({
      busy: true,
      messages: [...s.messages, user, { id: answerId, role: "assistant", content: "", labels: [], sources: [], state: "streaming" }],
    }));
    bot.setMood("thinking");
    bot.say(ar ? "أبحث في المعطيات…" : "Je cherche dans les données et le décret…", 0);

    const patch = (p: Partial<ChatMsg>) =>
      set((s) => ({ messages: s.messages.map((m) => (m.id === answerId ? { ...m, ...p } : m)) }));
    controller = new AbortController();
    let streamed = "";
    await streamChat(
      { message: text, history },
      {
        onToken: (tok) => {
          if (!streamed) {
            useBot.getState().setMood("speaking");
            useBot.getState().say(null);
          }
          streamed += tok;
          patch({ content: streamed });
        },
        onFinal: (f) => {
          patch({ content: f.message, labels: f.labels, sources: f.sources, state: "done" });
          const fallback = f.message.startsWith("Désolé") || f.message.startsWith("عذرًا") || f.message.startsWith("Sme7li");
          useBot.getState().setMood(fallback ? "sad" : "happy", 2200);
          useBot.getState().say(null);
        },
        onError: (code) => {
          patch({ content: ERRORS[code][ar ? 1 : 0], state: "error" });
          useBot.getState().setMood("sad", 2500);
          useBot.getState().say(null);
        },
      },
      controller.signal,
    );
    // aborted by the user
    const last = get().messages.find((m) => m.id === answerId);
    if (last?.state === "streaming") {
      patch({ state: streamed ? "done" : "error", content: streamed || (ar ? "تم الإيقاف." : "Arrêté.") });
      useBot.getState().setMood("idle");
      useBot.getState().say(null);
    }
    controller = null;
    set({ busy: false });
  },
}));

// The conversation belongs to the logged-in user: drop it (and stop any answer) when the user changes.
let chatOwner = useAuth.getState().me?.id ?? null;
useAuth.subscribe((st) => {
  const id = st.me?.id ?? null;
  if (id === chatOwner) return;
  chatOwner = id;
  useChat.getState().clear();
  useBot.getState().say(null);
  useBot.getState().setMood("idle");
});

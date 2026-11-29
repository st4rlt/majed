"use client";
// Shared state of the MAJED 3D bot: its mood (driven by the chat and forms), a short speech bubble,
// whether it follows the mouse around the screen, and whether the chat drawer is open.
import { create } from "zustand";

export type BotMood =
  | "idle"
  | "listening" // the user is typing
  | "thinking" // waiting for the first token
  | "speaking" // tokens are streaming
  | "happy" // answer OK / login OK / click
  | "sad" // error, fallback
  | "shy"; // password field: hands over the eyes

const FOLLOW_KEY = "majed.botFollow";

interface BotState {
  mood: BotMood;
  bubble: string | null;
  follow: boolean;
  chatOpen: boolean;
  setMood: (m: BotMood, ms?: number) => void;
  say: (text: string | null, ms?: number) => void;
  setFollow: (on: boolean) => void;
  setChatOpen: (on: boolean) => void;
}

let moodTimer: ReturnType<typeof setTimeout> | undefined;
let bubbleTimer: ReturnType<typeof setTimeout> | undefined;

export const useBot = create<BotState>((set) => ({
  mood: "idle",
  bubble: null,
  follow: false,
  chatOpen: false,
  /** Set a mood; with `ms`, go back to idle afterwards. */
  setMood: (mood, ms) => {
    clearTimeout(moodTimer);
    set({ mood });
    if (ms) moodTimer = setTimeout(() => set({ mood: "idle" }), ms);
  },
  say: (bubble, ms = 3500) => {
    clearTimeout(bubbleTimer);
    set({ bubble });
    if (bubble && ms) bubbleTimer = setTimeout(() => set({ bubble: null }), ms);
  },
  setFollow: (follow) => {
    set({ follow });
    try {
      localStorage.setItem(FOLLOW_KEY, follow ? "1" : "0");
    } catch {}
  },
  setChatOpen: (chatOpen) => set({ chatOpen }),
}));

export function restoreBotPrefs() {
  try {
    if (localStorage.getItem(FOLLOW_KEY) === "1") useBot.setState({ follow: true });
  } catch {}
}

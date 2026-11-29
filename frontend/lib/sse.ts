// Client for POST /chat (backend/app/routes_chat.py, sse-starlette). Parser taken from Dalila.
//   event: token  data: {"text": "..."}     (many)
//   event: final  data: ChatFinal             (once, last)
//   ": ping" comment lines are ignored. fetch + ReadableStream (EventSource cannot POST).
import { API_URL } from "./config";
import { getToken } from "./api";
import type { ChatFinal, ChatTurn } from "./shapes";

export type ChatErrorCode = "offline" | "unauthorized" | "invalid" | "server" | "interrupted";

interface SseEvent {
  event: string;
  data: string;
}

export class SseParser {
  private buffer = "";
  private event = "message";
  private data: string[] = [];

  push(chunk: string): SseEvent[] {
    this.buffer += chunk;
    const out: SseEvent[] = [];
    for (;;) {
      const m = /\r\n|\n|\r(?!$)/.exec(this.buffer);
      if (!m) break;
      const line = this.buffer.slice(0, m.index);
      this.buffer = this.buffer.slice(m.index + m[0].length);
      const ev = this.line(line);
      if (ev) out.push(ev);
    }
    return out;
  }

  end(): SseEvent[] {
    const out: SseEvent[] = [];
    if (this.buffer) {
      const ev = this.line(this.buffer);
      this.buffer = "";
      if (ev) out.push(ev);
    }
    const ev = this.line("");
    if (ev) out.push(ev);
    return out;
  }

  private line(line: string): SseEvent | null {
    if (line === "") {
      if (!this.data.length) {
        this.event = "message";
        return null;
      }
      const ev = { event: this.event, data: this.data.join("\n") };
      this.event = "message";
      this.data = [];
      return ev;
    }
    if (line.startsWith(":")) return null;
    const i = line.indexOf(":");
    const field = i === -1 ? line : line.slice(0, i);
    let value = i === -1 ? "" : line.slice(i + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "event") this.event = value;
    else if (field === "data") this.data.push(value);
    return null;
  }
}

export interface StreamHandlers {
  onToken: (text: string) => void;
  onFinal: (final: ChatFinal) => void;
  onError: (code: ChatErrorCode) => void;
}

/** POST /chat and dispatch the stream. Never throws; exactly one of onFinal / onError is called. */
export async function streamChat(
  body: { message: string; history: ChatTurn[]; lang?: string },
  h: StreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const token = getToken();
  let res: Response;
  try {
    res = await fetch(`${API_URL}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch {
    if (!signal.aborted) h.onError("offline");
    return;
  }
  if (!res.ok || !res.body) {
    h.onError(res.status === 401 ? "unauthorized" : res.status === 422 ? "invalid" : "server");
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = new SseParser();
  let done = false;

  const handle = (ev: SseEvent) => {
    if (done) return;
    try {
      if (ev.event === "token") {
        const text = (JSON.parse(ev.data) as { text?: unknown }).text;
        if (typeof text === "string") h.onToken(text);
      } else if (ev.event === "final") {
        const f = JSON.parse(ev.data) as Partial<ChatFinal>;
        done = true;
        h.onFinal({
          message: typeof f.message === "string" ? f.message : "",
          lang: f.lang ?? "fr",
          script: f.script ?? "latin",
          labels: Array.isArray(f.labels) ? f.labels : [],
          sources: Array.isArray(f.sources) ? f.sources : [],
          log_id: typeof f.log_id === "number" ? f.log_id : null,
        });
      }
    } catch {
      /* malformed event skipped */
    }
  };

  try {
    for (;;) {
      const { value, done: end } = await reader.read();
      if (end) break;
      for (const ev of parser.push(decoder.decode(value, { stream: true }))) handle(ev);
    }
    for (const ev of parser.push(decoder.decode())) handle(ev);
    for (const ev of parser.end()) handle(ev);
  } catch {
    if (signal.aborted) return;
  }
  if (!done && !signal.aborted) h.onError("interrupted");
}

export type User = { id: string; email: string; name: string; role: "admin" | "agent" };
const KEY = "beacon.token";
export const getToken = () => sessionStorage.getItem(KEY);
export const setToken = (t: string | null) => (t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY));

export class ApiError extends Error {
  constructor(public status: number, message: string, public requestId?: string) {
    super(message);
  }
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body = init.body;
  if (init.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(init.json);
  }
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers, body });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && token) {
      setToken(null);
      window.dispatchEvent(new Event("beacon:logout"));
    }
    throw new ApiError(res.status, data?.error?.message ?? res.statusText, data?.error?.request_id);
  }
  return data as T;
}

export type Source = { n: number; title: string; section: string; passage: string; supporting: string[]; score: number; document_id: string };
export type Answer = {
  conversation_id: string; message_id: string; answer: string; answerable: boolean; confidence: number;
  sources: Source[]; related: { title: string; section: string; document_id: string }[]; latency_ms: number; degraded: boolean;
  trace: Record<string, any>;
};

/** Ask with server-sent events: onToken gets the text as it arrives, resolves with the final answer object. */
export async function askStream(question: string, conversationId: string | undefined, onToken: (t: string) => void): Promise<Answer> {
  const token = getToken();
  let res: Response;
  try {
    res = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ question, conversation_id: conversationId }),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (!res.ok || !res.body) {
    const d = await res.json().catch(() => ({}));
    throw new ApiError(res.status, d?.error?.message ?? res.statusText, d?.error?.request_id);
  }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  let final: Answer | null = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const raw = buf.slice(0, i);
      buf = buf.slice(i + 2);
      const ev = /event: (\w+)/.exec(raw)?.[1];
      const data = /data: (.*)/s.exec(raw)?.[1];
      if (!ev || data === undefined) continue;
      if (ev === "token") onToken(JSON.parse(data));
      if (ev === "done") final = JSON.parse(data);
    }
  }
  if (!final) throw new ApiError(0, "The answer stream ended early. Try again.");
  return final;
}

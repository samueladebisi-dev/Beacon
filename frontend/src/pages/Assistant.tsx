import { Plus, Send, Trash2 } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Answer, api, askStream } from "../api";
import { AnswerCard } from "../components/AnswerCard";
import { ErrorBox, useFetch } from "../components/ui";

type Turn = { role: "user" | "assistant"; text: string; answer?: Answer; pending?: boolean; id?: string };
type Conv = { id: string; title: string };

export default function Assistant() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [cid, setCid] = useState<string | undefined>();
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const list = useFetch<Conv[]>("/api/chat/conversations", [cid]);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth" }); }, [turns]);

  const open = async (id: string) => {
    const c = await api<{ messages: any[] }>(`/api/chat/conversations/${id}`);
    setCid(id);
    setTurns(c.messages.map((m) => ({ role: m.role, text: m.content, id: m.id,
      answer: m.role === "assistant" && m.answerable ? ({ answerable: true, confidence: m.confidence ?? 0, sources: m.sources, related: [], latency_ms: 0, degraded: false, trace: {}, answer: m.content, message_id: m.id, conversation_id: id } as Answer) : undefined })));
  };
  const fresh = () => { setCid(undefined); setTurns([]); setError(null); };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const question = q.trim();
    if (question.length < 2 || busy) return;
    setQ(""); setError(null); setBusy(true);
    setTurns((t) => [...t, { role: "user", text: question }, { role: "assistant", text: "", pending: true }]);
    try {
      const a = await askStream(question, cid, (tok) => setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, text: x.text + tok } : x))));
      setCid(a.conversation_id);
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { role: "assistant", text: a.answer, answer: a, id: a.message_id } : x)));
    } catch (err) {
      setTurns((t) => t.slice(0, -2));
      setQ(question);
      setError(err);
    } finally { setBusy(false); }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[14rem,1fr]">
      <aside className="space-y-2">
        <button className="btn btn-ghost w-full justify-center" onClick={fresh}><Plus className="h-4 w-4" />New conversation</button>
        <ul className="space-y-1 text-sm">
          {(list.data ?? []).map((c) => (
            <li key={c.id} className="group flex items-center gap-1">
              <button className={`flex-1 truncate rounded px-2 py-1 text-left hover:bg-slate-100 ${c.id === cid ? "bg-slate-100 font-medium" : ""}`} onClick={() => open(c.id)}>{c.title}</button>
              <button aria-label={`Delete ${c.title}`} className="opacity-0 group-hover:opacity-100" onClick={async () => { await api(`/api/chat/conversations/${c.id}`, { method: "DELETE" }); if (c.id === cid) fresh(); list.reload(); }}><Trash2 className="h-3 w-3 text-slate-400" /></button>
            </li>))}
        </ul>
      </aside>
      <section className="flex min-h-[70vh] flex-col">
        <h1 className="mb-4 text-2xl font-semibold">Assistant</h1>
        <div className="flex-1 space-y-4" aria-live="polite">
          {turns.length === 0 && <p className="text-sm text-slate-500">Ask a question about accounts, billing, security or the API. Answers come only from the help articles, with sources. Try “How long is a password reset link valid?”</p>}
          {turns.map((t, i) => t.role === "user"
            ? <div key={i} className="ml-auto max-w-lg rounded-xl bg-brand-600 px-3 py-2 text-sm text-white">{t.text}</div>
            : <AnswerCard key={i} a={t.answer} text={t.pending && !t.text ? "Searching the documentation…" : t.text}
                onFeedback={(v) => t.id && api(`/api/chat/messages/${t.id}/feedback`, { method: "POST", json: { value: v } }).catch(setError)} />)}
          <div ref={end} />
        </div>
        {error ? <div className="mb-2"><ErrorBox error={error} /></div> : null}
        <form onSubmit={submit} className="sticky bottom-0 flex gap-2 bg-slate-50 py-3">
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask a support question…" aria-label="Question" maxLength={1000} />
          <button className="btn btn-primary" disabled={busy || q.trim().length < 2} aria-label="Send"><Send className="h-4 w-4" />Ask</button>
        </form>
      </section>
    </div>
  );
}

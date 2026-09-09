import { FileText, RefreshCw, Search, Trash2, Upload } from "lucide-react";
import { ChangeEvent, FormEvent, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Empty, ErrorBox, Spinner, useFetch } from "../components/ui";

type Doc = { id: string; title: string; category: string; filename: string; status: string; version: number; chunks: number; updated_at: string; error: string };
type Detail = Doc & { content: string; versions: { version: number; words: number }[]; logs: { level: string; stage: string; message: string }[] };
type Chunk = { id: string; section: string; text: string; words: number; flagged: boolean; flag_reason: string; embedding: { dim: number; norm: number } | null };
type Hit = { chunk_id: string; title: string; section: string; text: string; scores: Record<string, number> };

const tone = (s: string) => (s === "ready" ? "green" : s === "failed" ? "red" : "amber") as "green" | "red" | "amber";

export default function Knowledge() {
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const [filter, setFilter] = useState("");
  const docs = useFetch<Doc[]>(`/api/documents?q=${encodeURIComponent(filter)}`);
  const [sel, setSel] = useState<string | null>(null);
  const detail = useFetch<Detail>(sel ? `/api/documents/${sel}` : null, [sel]);
  const chunks = useFetch<Chunk[]>(sel ? `/api/documents/${sel}/chunks` : null, [sel]);
  const [msg, setMsg] = useState<unknown>(null);
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);

  const upload = async (e: ChangeEvent<HTMLInputElement>, versionOf?: string) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    try {
      await api(versionOf ? `/api/documents/${versionOf}/versions` : "/api/documents", { method: "POST", body: fd });
      setMsg(null);
      setTimeout(() => { docs.reload(); detail.reload(); chunks.reload(); }, 800);
    } catch (err) { setMsg(err); }
  };
  const search = async (e: FormEvent) => {
    e.preventDefault();
    if (q.trim().length < 2) return;
    try { setHits((await api<{ results: Hit[] }>(`/api/documents/search?q=${encodeURIComponent(q)}`)).results); setMsg(null); } catch (err) { setMsg(err); }
  };
  const act = async (fn: () => Promise<unknown>) => { try { await fn(); setMsg(null); docs.reload(); detail.reload(); chunks.reload(); } catch (err) { setMsg(err); } };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">Knowledge base</h1>
        {admin && <label className="btn btn-primary cursor-pointer"><Upload className="h-4 w-4" />Upload document
          <input type="file" className="sr-only" accept=".pdf,.docx,.txt,.md" onChange={(e) => upload(e)} aria-label="Upload document" /></label>}
      </div>
      {msg ? <ErrorBox error={msg} /> : null}
      <form onSubmit={search} className="flex gap-2">
        <input className="input" placeholder="Search the chunks the assistant retrieves from…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search chunks" />
        <button className="btn btn-ghost"><Search className="h-4 w-4" />Search</button>
      </form>
      {hits && (
        <section className="card p-4" aria-label="Search results">
          <div className="mb-2 flex justify-between text-sm font-medium">Top passages <button className="text-xs text-slate-500" onClick={() => setHits(null)}>Close</button></div>
          {hits.length === 0 ? <Empty>No passages matched.</Empty> : <ol className="space-y-2 text-sm">{hits.map((h) => (
            <li key={h.chunk_id} className="rounded-lg border border-slate-200 p-2"><div className="font-medium">{h.title} <span className="font-normal text-slate-500">· {h.section.split(" > ").slice(1).join(" > ")}</span></div>
              <p className="text-xs text-slate-600">{h.text.slice(0, 220)}</p><div className="mt-1 text-xs text-slate-400">rerank {h.scores.rerank} · bm25 {h.scores.bm25} · dense {h.scores.dense}</div></li>))}</ol>}
        </section>)}
      <div className="grid gap-4 lg:grid-cols-[22rem,1fr]">
        <section className="card overflow-hidden">
          <div className="border-b border-slate-200 p-2"><input className="input" placeholder="Filter documents" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter documents" /></div>
          {docs.loading ? <Spinner /> : docs.error ? <ErrorBox error={docs.error} /> : (docs.data ?? []).length === 0 ? <Empty>No documents{filter ? " match" : " yet. Upload a PDF, DOCX, TXT or Markdown file"}.</Empty> : (
            <ul className="max-h-[60vh] divide-y divide-slate-100 overflow-auto">
              {docs.data!.map((d) => (
                <li key={d.id}><button className={`flex w-full items-start gap-2 p-3 text-left hover:bg-slate-50 ${sel === d.id ? "bg-brand-50" : ""}`} onClick={() => setSel(d.id)}>
                  <FileText className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" /><span className="min-w-0 flex-1"><span className="block truncate text-sm font-medium">{d.title}</span>
                    <span className="text-xs text-slate-500">{d.category} · v{d.version} · {d.chunks} chunks</span></span><Badge tone={tone(d.status)}>{d.status}</Badge></button></li>))}
            </ul>)}
        </section>
        <section className="card min-h-[20rem] p-4">
          {!sel ? <Empty>Select a document to read it and inspect how it was chunked and embedded.</Empty> : detail.loading ? <Spinner /> : detail.error ? <ErrorBox error={detail.error} /> : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div><h2 className="text-lg font-semibold">{detail.data!.title}</h2><p className="text-xs text-slate-500">{detail.data!.filename} · version {detail.data!.version} · {chunks.data?.length ?? 0} chunks</p></div>
                {admin && <div className="flex gap-2">
                  <label className="btn btn-ghost cursor-pointer text-xs">New version<input type="file" className="sr-only" accept=".pdf,.docx,.txt,.md" onChange={(e) => upload(e, sel)} aria-label="Upload new version" /></label>
                  <button className="btn btn-ghost text-xs" onClick={() => act(() => api(`/api/documents/${sel}/reprocess`, { method: "POST" }))}><RefreshCw className="h-3 w-3" />Reprocess</button>
                  <button className="btn btn-ghost text-xs !text-red-700" onClick={() => { if (confirm(`Delete “${detail.data!.title}” and all its versions?`)) act(async () => { await api(`/api/documents/${sel}`, { method: "DELETE" }); setSel(null); }); }}><Trash2 className="h-3 w-3" />Delete</button></div>}
              </div>
              {detail.data!.error && <ErrorBox error={detail.data!.error} />}
              <details><summary className="cursor-pointer text-sm font-medium">Document text</summary><pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded bg-slate-50 p-3 text-xs">{detail.data!.content}</pre></details>
              <div><h3 className="mb-2 text-sm font-medium">Chunks</h3>
                <ul className="max-h-72 space-y-2 overflow-auto text-xs">{(chunks.data ?? []).map((c) => (
                  <li key={c.id} className="rounded-lg border border-slate-200 p-2"><div className="mb-1 flex flex-wrap gap-2 text-slate-500"><span className="font-medium text-slate-700">{c.section}</span><span>{c.words} words</span>
                    {c.embedding && <span>embedding dim {c.embedding.dim}</span>}{c.flagged && <Badge tone="red">quarantined: {c.flag_reason}</Badge>}</div>{c.text}</li>))}</ul></div>
              <div><h3 className="mb-1 text-sm font-medium">Processing log</h3><ul className="text-xs text-slate-600">{detail.data!.logs.map((l, i) => <li key={i}>{l.stage}: {l.message}</li>)}</ul></div>
            </div>)}
        </section>
      </div>
    </div>
  );
}

import { RefreshCw } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner, Stat, useFetch } from "../components/ui";

const KINDS = ["audit", "processing", "errors"] as const;

export default function Admin() {
  const health = useFetch<any>("/api/admin/health");
  const config = useFetch<any>("/api/admin/config");
  const [kind, setKind] = useState<(typeof KINDS)[number]>("audit");
  const logs = useFetch<any[]>(`/api/admin/logs/${kind}`, [kind]);
  const users = useFetch<any[]>("/api/admin/users");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<unknown>(null);
  if (health.loading) return <Spinner />;
  const h = health.data;
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-semibold">Admin</h1>
        <button className="btn btn-ghost" onClick={async () => { try { const r = await api<any>("/api/admin/reindex", { method: "POST" }); setMsg(`Index rebuilt: ${r.chunks} chunks`); setErr(null); health.reload(); } catch (e) { setErr(e); } }}><RefreshCw className="h-4 w-4" />Rebuild index</button></div>
      {msg && <p className="text-sm text-emerald-700" role="status">{msg}</p>}
      {err ? <ErrorBox error={err} /> : null}
      {health.error ? <ErrorBox error={health.error} /> : h && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Stat label="Database" value={h.database === "ok" ? <Badge tone="green">ok</Badge> : <Badge tone="red">error</Badge>} />
          <Stat label="Index" value={`${h.index.chunks} chunks`} hint={`${h.index.documents} documents · ${h.index.vector_index}`} />
          <Stat label="Answer generator" value={h.provider} hint={`uptime ${Math.round(h.uptime_s / 60)} min`} />
          <Stat label="Needs attention" value={h.failed_documents + h.quarantined_chunks} hint={`${h.failed_documents} failed docs · ${h.quarantined_chunks} quarantined chunks`} />
        </div>)}
      {config.data && <section className="card p-4"><h2 className="mb-2 text-sm font-medium">Configuration (read-only; secrets never shown)</h2>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm md:grid-cols-3">{Object.entries(config.data).filter(([, v]) => typeof v !== "object" || v === null).map(([k, v]) => <div key={k}><dt className="text-xs text-slate-500">{k}</dt><dd>{String(v)}</dd></div>)}</dl></section>}
      <section className="card p-4"><div className="mb-3 flex gap-2" role="tablist">{KINDS.map((k) => <button key={k} role="tab" aria-selected={k === kind} className={`btn ${k === kind ? "btn-primary" : "btn-ghost"}`} onClick={() => setKind(k)}>{k} log</button>)}</div>
        {logs.loading ? <Spinner /> : logs.error ? <ErrorBox error={logs.error} /> : <div className="max-h-96 overflow-auto"><table className="w-full text-left text-xs"><tbody>{(logs.data ?? []).map((r, i) => <tr key={i} className="border-t border-slate-100"><td className="whitespace-nowrap p-1.5 text-slate-500">{String(r.at).slice(0, 19).replace("T", " ")}</td><td className="p-1.5">{r.actor ?? r.level ?? r.status}</td><td className="p-1.5 font-medium">{r.action ?? r.stage ?? r.path}</td><td className="p-1.5 text-slate-600">{r.target ?? r.message}</td></tr>)}</tbody></table></div>}</section>
      {users.data && <section className="card p-4"><h2 className="mb-2 text-sm font-medium">Users</h2><ul className="text-sm">{users.data.map((u) => <li key={u.id}>{u.email} <Badge tone="slate">{u.role}</Badge></li>)}</ul></section>}
    </div>
  );
}

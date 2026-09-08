import { Play } from "lucide-react";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Empty, ErrorBox, Spinner, Stat, pct, useFetch } from "../components/ui";

type Block = {
  cases: number; accuracy: number; accuracy_answerable: number;
  retrieval: Record<string, number>; answer: Record<string, number>;
  abstention: { precision: number; recall: number; f1: number; true_refusals: number; wrong_refusals: number; missed_refusals: number };
};
type Run = { id: string; name: string; status: string; config: { mode: string; embedder: any; provider: string }; dataset_sha256: string;
  summary: { progress?: number; total?: number; test_split: Block; dev_split: Block; overall: Block; by_category: Record<string, { cases: number; accuracy: number }>; failures: Record<string, number> } };
type Result = { case_id: string; category: string; split: string; question: string; expected_answer: string; answer: string; correct: boolean; failure: string | null; confidence: number };
const MODES = ["bm25", "dense", "hybrid", "hybrid_rerank"];

export default function Evaluation() {
  const { user } = useAuth();
  const runs = useFetch<Run[]>("/api/evaluation/runs");
  const [sel, setSel] = useState<string | null>(null);
  const [mode, setMode] = useState("hybrid_rerank");
  const [err, setErr] = useState<unknown>(null);
  const run = runs.data?.find((r) => r.id === (sel ?? runs.data?.[0]?.id));
  const running = runs.data?.some((r) => r.status === "running");
  useEffect(() => { if (!running) return; const t = setInterval(runs.reload, 1500); return () => clearInterval(t); }, [running]);  // eslint-disable-line
  const results = useFetch<Result[]>(run && run.status === "done" ? `/api/evaluation/runs/${run.id}/results?failed_only=true` : null, [run?.id]);

  if (runs.loading) return <Spinner />;
  const s = run?.summary;
  const t = s?.test_split;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">Evaluation</h1>
        {user?.role === "admin" && (
          <div className="flex gap-2"><select className="input !w-auto" value={mode} onChange={(e) => setMode(e.target.value)} aria-label="Retrieval mode">{MODES.map((m) => <option key={m}>{m}</option>)}</select>
            <button className="btn btn-primary" disabled={!!running} onClick={async () => { try { const r = await api<Run>("/api/evaluation/runs", { method: "POST", json: { name: `${mode} run`, mode } }); setSel(r.id); runs.reload(); setErr(null); } catch (e) { setErr(e); } }}><Play className="h-4 w-4" />Run benchmark</button></div>)}
      </div>
      {err ? <ErrorBox error={err} /> : null}
      {runs.error ? <ErrorBox error={runs.error} /> : null}
      {!run ? <Empty>No evaluation has been run yet.{user?.role === "admin" ? " Choose a mode and run the benchmark." : ""}</Empty> : (
        <>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <select className="input !w-auto" value={run.id} onChange={(e) => setSel(e.target.value)} aria-label="Run">{runs.data!.map((r) => <option key={r.id} value={r.id}>{r.name} · {r.config.mode} · {r.status}</option>)}</select>
            <Badge tone="slate">embeddings: {run.config.embedder?.provider ?? "unknown"} ({run.config.embedder?.dim ?? "?"}-d)</Badge><Badge tone="slate">answers: {run.config.provider}</Badge>
          </div>
          {run.status === "running" && <Spinner label={`Running ${s?.progress ?? 0}/${s?.total ?? "…"} cases`} />}
          {run.status === "failed" && <ErrorBox error="This run failed. See the admin error log." />}
          {t && (
            <>
              <p className="text-sm text-slate-600">Headline numbers are the held-out <b>test split</b> ({t.cases} cases). The dev split ({s!.dev_split.cases} cases) was used to choose the refusal threshold and is reported separately. Retrieval metrics measure finding the right article; answer metrics measure what the assistant wrote.</p>
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <Stat label="Answer accuracy (test)" value={pct(t.accuracy)} hint="every expected fact present, or a correct refusal" />
                <Stat label="Correct article in top 5" value={pct(t.retrieval.hit_rate)} hint={`MRR ${t.retrieval.mrr.toFixed(2)} · nDCG ${t.retrieval.ndcg.toFixed(2)}`} />
                <Stat label="Faithfulness" value={pct(t.answer.faithfulness)} hint={`hallucination rate ${pct(t.answer.hallucination_rate)}`} />
                <Stat label="Refusal F1" value={t.abstention.f1.toFixed(2)} hint={`${t.abstention.wrong_refusals} wrong refusals, ${t.abstention.missed_refusals} missed`} />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <section className="card p-4"><h2 className="mb-3 text-sm font-medium">Accuracy by question type (all splits)</h2>
                  <ResponsiveContainer width="100%" height={260}><BarChart data={Object.entries(s!.by_category).map(([k, v]) => ({ name: k.replace("_", " "), accuracy: Math.round(v.accuracy * 100) }))} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid horizontal={false} strokeDasharray="3 3" /><XAxis type="number" domain={[0, 100]} fontSize={11} unit="%" /><YAxis type="category" dataKey="name" fontSize={11} width={110} /><Tooltip /><Bar dataKey="accuracy" fill="#3b6cf6" /></BarChart></ResponsiveContainer></section>
                <section className="card p-4"><h2 className="mb-3 text-sm font-medium">Retrieval metrics (test split)</h2>
                  <table className="w-full text-sm"><tbody>{Object.entries(t.retrieval).map(([k, v]) => <tr key={k} className="border-b border-slate-100"><td className="py-1 text-slate-500">{k.replace(/_/g, " ")}</td><td className="py-1 text-right font-medium">{v.toFixed(3)}</td></tr>)}</tbody></table>
                  <h2 className="mb-1 mt-4 text-sm font-medium">Failure causes (all splits)</h2>
                  <ul className="text-sm">{Object.entries(s!.failures).map(([k, v]) => <li key={k} className="flex justify-between"><span className="text-slate-600">{k.replace(/_/g, " ")}</span><span>{v}</span></li>)}</ul></section>
              </div>
              <section className="card p-4"><h2 className="mb-3 text-sm font-medium">Failed cases</h2>
                {results.loading ? <Spinner /> : (results.data ?? []).length === 0 ? <Empty>No failures.</Empty> : (
                  <div className="overflow-auto"><table className="w-full text-left text-xs"><thead className="text-slate-500"><tr><th className="p-2">Case</th><th>Question</th><th>Expected</th><th>Got</th><th>Cause</th></tr></thead>
                    <tbody>{results.data!.map((r) => <tr key={r.case_id} className="border-t border-slate-100 align-top"><td className="p-2">{r.case_id}<div className="text-slate-400">{r.category} · {r.split}</div></td><td className="pr-2">{r.question}</td><td className="pr-2">{r.expected_answer}</td><td className="pr-2">{r.answer.slice(0, 160)}</td><td><Badge tone="red">{r.failure?.replace(/_/g, " ")}</Badge></td></tr>)}</tbody></table></div>)}</section>
            </>)}
        </>)}
    </div>
  );
}

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorBox, Spinner, Stat, pct, useFetch } from "../components/ui";

type Overview = {
  questions: number; answered: number; refused: number; answer_rate: number | null; avg_confidence: number | null;
  latency_ms: { p50: number | null; p95: number | null }; helpful: number; not_helpful: number; documents: number;
  by_day: { date: string; answered: number; refused: number }[]; top_documents: { title: string; citations: number }[];
  latest_evaluation: { name: string; mode: string; test_accuracy: number | null } | null;
  unanswered_questions: { question: string; confidence: number }[];
};

export default function Dashboard() {
  const { data, error, loading } = useFetch<Overview>("/api/analytics/overview?days=14");
  if (loading) return <Spinner />;
  if (error) return <ErrorBox error={error} />;
  const d = data!;
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Dashboard</h1>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Questions (14 days)" value={d.questions} hint={`${d.documents} documents in the knowledge base`} />
        <Stat label="Answer rate" value={pct(d.answer_rate)} hint={`${d.refused} refused: not covered by the docs`} />
        <Stat label="Median latency" value={d.latency_ms.p50 == null ? "–" : `${d.latency_ms.p50} ms`} hint={`p95 ${d.latency_ms.p95 ?? "–"} ms`} />
        <Stat label="Latest benchmark (test split)" value={pct(d.latest_evaluation?.test_accuracy)} hint={d.latest_evaluation ? `${d.latest_evaluation.mode}` : "No run yet"} />
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <section className="card p-4 lg:col-span-2" aria-label="Questions per day">
          <h2 className="mb-3 text-sm font-medium">Questions per day</h2>
          {d.questions === 0 ? <p className="p-8 text-center text-sm text-slate-500">No questions yet. Ask one in the Assistant.</p> : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={d.by_day}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" tickFormatter={(x) => x.slice(5)} fontSize={11} /><YAxis allowDecimals={false} fontSize={11} />
                <Tooltip /><Legend /><Bar dataKey="answered" stackId="a" fill="#3b6cf6" /><Bar dataKey="refused" stackId="a" fill="#f59e0b" /></BarChart>
            </ResponsiveContainer>)}
        </section>
        <section className="card p-4"><h2 className="mb-3 text-sm font-medium">Most cited articles</h2>
          {d.top_documents.length === 0 ? <p className="text-sm text-slate-500">Nothing cited yet.</p> :
            <ul className="space-y-2 text-sm">{d.top_documents.map((t) => <li key={t.title} className="flex justify-between gap-2"><span className="truncate">{t.title}</span><span className="text-slate-500">{t.citations}</span></li>)}</ul>}
        </section>
      </div>
      <section className="card p-4"><h2 className="mb-1 text-sm font-medium">Questions the docs could not answer</h2>
        <p className="mb-3 text-xs text-slate-500">Gaps in the documentation: candidates for new articles.</p>
        {d.unanswered_questions.length === 0 ? <p className="text-sm text-slate-500">None recently.</p> :
          <ul className="space-y-1 text-sm">{d.unanswered_questions.map((u, i) => <li key={i}>“{u.question}” <span className="text-xs text-slate-400">confidence {u.confidence?.toFixed(2)}</span></li>)}</ul>}
      </section>
    </div>
  );
}

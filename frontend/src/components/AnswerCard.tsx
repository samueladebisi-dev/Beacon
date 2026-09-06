import { ChevronDown, ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { Answer } from "../api";
import { Badge } from "./ui";

export function AnswerCard({ a, text, onFeedback }: { a?: Answer; text: string; onFeedback?: (v: 1 | -1) => void }) {
  const [open, setOpen] = useState(false);
  const [fb, setFb] = useState<number | null>(null);
  return (
    <div className="card max-w-2xl space-y-3 p-4">
      <p className="whitespace-pre-wrap text-sm leading-relaxed">{text}</p>
      {a && a.answerable && (
        <>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge tone={a.confidence >= 0.6 ? "green" : "amber"}>confidence {a.confidence.toFixed(2)}</Badge>
            <Badge tone="slate">{a.latency_ms} ms</Badge>
            {a.degraded && <Badge tone="amber">fallback generator used</Badge>}
          </div>
          <div>
            <div className="mb-1 text-xs font-medium text-slate-500">Sources</div>
            <ul className="space-y-1">
              {a.sources.map((s) => (
                <li key={s.n} className="rounded-lg border border-slate-200 p-2 text-sm">
                  <span className="font-medium">[{s.n}] {s.title}</span><span className="text-slate-500"> · {s.section.split(" > ").slice(1).join(" > ") || "overview"}</span>
                  <blockquote className="mt-1 border-l-2 border-brand-500 pl-2 text-xs text-slate-600">{s.supporting.join(" ")}</blockquote>
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
      {a && !a.answerable && a.related.length > 0 && (
        <div className="text-xs text-slate-500">Closest articles: {a.related.map((r) => r.title).join(", ")}</div>
      )}
      {a && (
        <div className="flex items-center justify-between">
          <div className="flex gap-1">
            {([1, -1] as const).map((v) => (
              <button key={v} aria-label={v === 1 ? "Helpful" : "Not helpful"} aria-pressed={fb === v} className={`btn btn-ghost !px-2 !py-1 ${fb === v ? "!border-brand-500 !text-brand-700" : ""}`}
                onClick={() => { setFb(v); onFeedback?.(v); }}>{v === 1 ? <ThumbsUp className="h-3 w-3" /> : <ThumbsDown className="h-3 w-3" />}</button>
            ))}
          </div>
          <button className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800" onClick={() => setOpen(!open)} aria-expanded={open}>
            <ChevronDown className={`h-3 w-3 transition ${open ? "rotate-180" : ""}`} />How this answer was found
          </button>
        </div>
      )}
      {a && open && (
        <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1 rounded-lg bg-slate-50 p-3 text-xs">
          <dt className="text-slate-500">Decision</dt><dd>{a.trace.decision}</dd>
          <dt className="text-slate-500">Search used</dt><dd>{a.trace.reformulated}</dd>
          <dt className="text-slate-500">Mode</dt><dd>{a.trace.mode}, threshold {a.trace.threshold}</dd>
          <dt className="text-slate-500">Candidates</dt>
          <dd><ol className="list-decimal pl-4">{(a.trace.candidates ?? []).map((c: any, i: number) => <li key={i}>{c.title} ({c.section.split(" > ").slice(1).join(" > ")}) rerank {c.scores?.rerank}</li>)}</ol></dd>
          {a.trace.grounding && (<><dt className="text-slate-500">Grounding</dt><dd>{(a.trace.grounding.faithfulness * 100).toFixed(0)}% of the answer is supported by the passages</dd></>)}
        </dl>
      )}
    </div>
  );
}

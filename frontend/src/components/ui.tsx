import { AlertTriangle, Loader2 } from "lucide-react";
import { ReactNode } from "react";

export const Spinner = ({ label = "Loading" }: { label?: string }) => (
  <div role="status" className="flex items-center gap-2 p-6 text-sm text-slate-500"><Loader2 className="h-4 w-4 animate-spin" />{label}…</div>
);
export const ErrorBox = ({ error }: { error: unknown }) => (
  <div role="alert" className="flex gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{error instanceof Error ? error.message : String(error)}
  </div>
);
export const Empty = ({ children }: { children: ReactNode }) => <div className="p-8 text-center text-sm text-slate-500">{children}</div>;
export const Stat = ({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) => (
  <div className="card p-4"><div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
    <div className="mt-1 text-2xl font-semibold">{value}</div>{hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}</div>
);
export const pct = (x: number | null | undefined) => (x == null ? "–" : `${(x * 100).toFixed(1)}%`);
export const Badge = ({ tone, children }: { tone: "green" | "red" | "amber" | "slate"; children: ReactNode }) => {
  const c = { green: "bg-emerald-50 text-emerald-700", red: "bg-red-50 text-red-700", amber: "bg-amber-50 text-amber-800", slate: "bg-slate-100 text-slate-600" }[tone];
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${c}`}>{children}</span>;
};
export function useFetch<T>(path: string | null, deps: unknown[] = []) {
  const [state, set] = React.useState<{ data?: T; error?: unknown; loading: boolean }>({ loading: true });
  const [tick, setTick] = React.useState(0);
  React.useEffect(() => {
    if (!path) return;
    let live = true;
    set((s) => ({ ...s, loading: true }));
    import("../api").then(({ api }) => api<T>(path).then((data) => live && set({ data, loading: false }), (error) => live && set({ error, loading: false })));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, tick, ...deps]);
  return { ...state, reload: () => setTick((t) => t + 1) };
}
import * as React from "react";

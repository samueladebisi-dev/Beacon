import { FormEvent, useState } from "react";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/ui";

export default function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError(null);
    try { await login(email, password); } catch (err) { setError(err); } finally { setBusy(false); }
  };
  return (
    <div className="mx-auto mt-24 w-full max-w-sm p-4">
      <h1 className="mb-1 text-2xl font-semibold">Beacon Support</h1>
      <p className="mb-6 text-sm text-slate-500">Sign in to the support assistant.</p>
      <form onSubmit={submit} className="card space-y-4 p-5">
        <label className="block text-sm">Email<input className="input mt-1" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" /></label>
        <label className="block text-sm">Password<input className="input mt-1" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" /></label>
        {error ? <ErrorBox error={error} /> : null}
        <button className="btn btn-primary w-full justify-center" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
      <p className="mt-4 text-xs text-slate-500">Demo accounts: see the README (development data only).</p>
    </div>
  );
}

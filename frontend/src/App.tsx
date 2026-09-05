import { BarChart3, BookOpen, FlaskConical, LayoutDashboard, LogOut, MessageSquare, Shield } from "lucide-react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import { Spinner } from "./components/ui";
import Admin from "./pages/Admin";
import Assistant from "./pages/Assistant";
import Dashboard from "./pages/Dashboard";
import Evaluation from "./pages/Evaluation";
import Knowledge from "./pages/Knowledge";
import Login from "./pages/Login";

const nav = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/assistant", label: "Assistant", icon: MessageSquare },
  { to: "/knowledge", label: "Knowledge", icon: BookOpen },
  { to: "/evaluation", label: "Evaluation", icon: FlaskConical },
  { to: "/admin", label: "Admin", icon: Shield, admin: true },
];

export default function App() {
  const { user, loading, logout } = useAuth();
  if (loading) return <Spinner label="Signing you in" />;
  if (!user) return <Routes><Route path="*" element={<Login />} /></Routes>;
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-56 shrink-0 flex-col border-r border-slate-200 bg-white p-4 md:flex">
        <div className="mb-6 flex items-center gap-2 text-lg font-semibold"><BarChart3 className="h-5 w-5 text-brand-600" />Beacon Support</div>
        <nav className="flex flex-1 flex-col gap-1" aria-label="Main">
          {nav.filter((n) => !n.admin || user.role === "admin").map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end}
              className={({ isActive }) => `flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${isActive ? "bg-brand-50 font-medium text-brand-700" : "text-slate-600 hover:bg-slate-50"}`}>
              <n.icon className="h-4 w-4" />{n.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-200 pt-3 text-xs text-slate-500">
          <div className="truncate">{user.email}</div><div className="capitalize">{user.role}</div>
          <button className="mt-2 flex items-center gap-1 text-slate-600 hover:text-slate-900" onClick={logout}><LogOut className="h-3 w-3" />Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-8">
        <nav className="mb-4 flex gap-3 overflow-x-auto text-sm md:hidden" aria-label="Mobile">
          {nav.filter((n) => !n.admin || user.role === "admin").map((n) => <NavLink key={n.to} to={n.to} end={n.end} className="whitespace-nowrap text-brand-700">{n.label}</NavLink>)}
        </nav>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route path="/knowledge" element={<Knowledge />} />
          <Route path="/evaluation" element={<Evaluation />} />
          <Route path="/admin" element={user.role === "admin" ? <Admin /> : <Navigate to="/" />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  );
}

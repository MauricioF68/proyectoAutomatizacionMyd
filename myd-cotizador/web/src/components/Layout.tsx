import { BarChart3, CalendarDays, ClipboardCheck, FileSearch, Home, Inbox, LogOut, Package } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { sesion } from "../lib/api";
import { cn } from "../lib/utils";

const MENU = [
  { a: "/", t: "Inicio", i: Home },
  { a: "/bandeja", t: "Solicitudes", i: Inbox },
  { a: "/aprobacion", t: "Histórico de cotizaciones", i: ClipboardCheck },
  { a: "/agenda", t: "Agenda", i: CalendarDays },
  { a: "/reportes", t: "Reportes", i: BarChart3 },
  { a: "/catalogo", t: "Catálogo", i: Package },
  { a: "/trazabilidad", t: "Trazabilidad y calidad", i: FileSearch },
];
const ROL = { vendedor: "Vendedor", aprobador: "Aprobador", administrador: "Administrador" };

export default function Layout() {
  const u = sesion.leer()?.usuario;
  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 flex w-64 flex-col bg-marca-700 text-marca-100">
        <div className="px-5 py-6">
          <p className="text-lg font-semibold text-white">MYD Cotizador</p>
          <p className="text-xs text-marca-100/70">Controles Industriales S.R.L.</p>
        </div>
        <nav className="flex-1 space-y-1 px-3">
          {MENU.map(({ a, t, i: Icono }) => (
            <NavLink key={a} to={a} end={a === "/"}
              className={({ isActive }) => cn("flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition",
                isActive ? "bg-white/15 font-medium text-white" : "hover:bg-white/10")}>
              <Icono size={17} /> {t}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-white/10 px-5 py-4 text-sm">
          <p className="font-medium text-white">{u?.nombre}</p>
          <p className="text-xs text-marca-100/70">{u ? ROL[u.rol] : ""}</p>
          <button onClick={sesion.cerrar} className="mt-3 flex items-center gap-2 text-xs hover:text-white"><LogOut size={14} /> Cerrar sesión</button>
        </div>
      </aside>
      <main className="ml-64 flex-1 px-8 py-7"><Outlet /></main>
    </div>
  );
}

export const Encabezado = ({ titulo, sub, children }: { titulo: string; sub?: string; children?: React.ReactNode }) => (
  <div className="mb-6 flex items-end justify-between gap-4">
    <div>
      <h1 className="text-2xl font-semibold text-slate-900">{titulo}</h1>
      {sub && <p className="mt-1 text-sm text-slate-500">{sub}</p>}
    </div>
    <div className="flex gap-2">{children}</div>
  </div>
);

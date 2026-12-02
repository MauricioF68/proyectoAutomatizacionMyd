import { AlertTriangle, CalendarClock, Inbox, MailQuestion } from "lucide-react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Encabezado } from "../components/Layout";
import { Insignia, Indicador, Tarjeta, TituloTarjeta, useDatos } from "../components/ui";
import { api } from "../lib/api";
import { usd } from "../lib/utils";

type Resumen = {
  totales: Record<string, number | null>; hoy: Record<string, number | null>; serie: Record<string, number | string>[];
  pendientes: number; respuestas_pendientes: number; correos_dudosos: number; por_agendar: number;
  modos: { modelo: string; correo: string; calendario: string };
};

export default function Inicio() {
  const { datos: r } = useDatos(() => api.get<Resumen>("/resumen"));
  if (!r) return <p className="text-slate-500">Cargando…</p>;
  const t = r.totales;
  const tareas = [
    { n: r.pendientes, t: "cotizaciones por aprobar", a: "/bandeja", i: AlertTriangle },
    { n: r.respuestas_pendientes, t: "respuestas al cliente por aprobar", a: "/bandeja", i: Inbox },
    { n: r.correos_dudosos, t: "correos dudosos por revisar", a: "/bandeja?pestana=por_revisar", i: MailQuestion },
    { n: r.por_agendar, t: "visitas por confirmar", a: "/agenda", i: CalendarClock },
  ];
  return (
    <>
      <Encabezado titulo="Inicio" sub="Resumen de la operación comercial">
        <Insignia tono={r.modos.modelo === "local" ? "amber" : "green"}>Modelo: {r.modos.modelo}</Insignia>
        <Insignia tono={r.modos.correo === "gmail" ? "green" : "amber"}>Correo: {r.modos.correo}</Insignia>
        <Insignia tono={r.modos.calendario === "google" ? "green" : "amber"}>Calendario: {r.modos.calendario}</Insignia>
      </Encabezado>
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {tareas.map(({ n, t: texto, a, i: Icono }) => (
          <Link key={texto} to={a} className={`flex items-center gap-3 rounded-xl border p-4 transition hover:shadow ${n ? "border-amber-300 bg-amber-50" : "border-slate-200 bg-white"}`}>
            <Icono className={n ? "text-amber-600" : "text-slate-400"} size={22} />
            <div><p className="text-2xl font-semibold">{n}</p><p className="text-xs text-slate-600">{texto}</p></div>
          </Link>
        ))}
      </div>
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Indicador titulo="Solicitudes" valor={t.recibidas} detalle={`${r.hoy.recibidas ?? 0} hoy`} />
        <Indicador titulo="Enviadas" valor={t.enviadas} />
        <Indicador titulo="Tasa de aceptación" valor={t.tasa_aceptacion === null ? "—" : `${t.tasa_aceptacion} %`} detalle={`${t.ganadas} ganadas`} />
        <Indicador titulo="Monto cotizado" valor={usd(t.monto_cotizado)} detalle={`Ganado ${usd(t.monto_ganado)}`} />
        <Indicador titulo="Tiempo de respuesta" valor={t.horas_respuesta_media === null ? "—" : `${t.horas_respuesta_media} h`} detalle="de borrador a envío" />
      </div>
      <Tarjeta>
        <TituloTarjeta titulo="Últimos 14 días" sub="Solicitudes recibidas, enviadas y ganadas por día" />
        <div className="h-72 p-4">
          <ResponsiveContainer>
            <BarChart data={r.serie}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="periodo" fontSize={12} /><YAxis allowDecimals={false} fontSize={12} /><Tooltip /><Legend />
              <Bar dataKey="recibidas" name="Recibidas" fill="#94a3b8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="enviadas" name="Enviadas" fill="#2f5b8c" radius={[4, 4, 0, 0]} />
              <Bar dataKey="ganadas" name="Ganadas" fill="#059669" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Tarjeta>
    </>
  );
}

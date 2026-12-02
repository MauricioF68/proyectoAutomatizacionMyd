import { Download } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Encabezado } from "../components/Layout";
import { avisar, Boton, Entrada, Etiqueta, Indicador, Insignia, Selector, Tabla, Tarjeta, TituloTarjeta, useDatos, Vacio } from "../components/ui";
import { api } from "../lib/api";
import { ESTADOS, fecha, usd } from "../lib/utils";

type Rep = {
  totales: Record<string, number | null>; por_estado: Record<string, number>; serie: Record<string, string | number>[];
  por_cliente: { cliente: string; cotizaciones: number; ganadas: number; monto_cotizado: number; monto_ganado: number }[];
  por_servicio: { servicio: string; unidades: number }[];
  cotizaciones: { numero: string; fecha: string; empresa: string; estado: string; total: string | null; canal: string }[];
};
const COLOR: Record<string, string> = { borrador: "#f59e0b", enviada: "#2f5b8c", aceptada: "#7c3aed", agendada: "#059669", rechazada: "#94a3b8", escalada: "#dc2626", vencida: "#cbd5e1" };

export default function Reportes() {
  const hoy = new Date().toISOString().slice(0, 10);
  const [desde, setDesde] = useState(new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10));
  const [hasta, setHasta] = useState(hoy);
  const [agrupar, setAgrupar] = useState("dia");
  const q = `?desde=${desde}&hasta=${hasta}&agrupar=${agrupar}`;
  const { datos: r } = useDatos(() => api.get<Rep>(`/reportes${q}`), [q]);
  const excel = async () => {
    try { const url = await api.archivo(`/reportes/excel${q}`); const a = document.createElement("a"); a.href = url; a.download = `reporte_${desde}_${hasta}.xlsx`; a.click(); }
    catch (e) { avisar((e as Error).message, "red"); }
  };
  const t = r?.totales;
  return (
    <>
      <Encabezado titulo="Reportes" sub="Qué llegó, qué se aprobó y qué se ganó en el periodo">
        <Boton variante="secundario" onClick={excel}><Download size={16} /> Exportar a Excel</Boton>
      </Encabezado>
      <Tarjeta className="mb-6 flex flex-wrap items-end gap-4 p-4">
        <div><Etiqueta>Desde</Etiqueta><Entrada type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></div>
        <div><Etiqueta>Hasta</Etiqueta><Entrada type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></div>
        <div><Etiqueta>Agrupar por</Etiqueta><Selector value={agrupar} onChange={(e) => setAgrupar(e.target.value)}><option value="dia">Día</option><option value="semana">Semana</option><option value="mes">Mes</option></Selector></div>
      </Tarjeta>
      {!r || !t ? <p className="text-slate-500">Cargando…</p> : (<>
        <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-6">
          <Indicador titulo="Recibidas" valor={t.recibidas} />
          <Indicador titulo="Aprobadas y enviadas" valor={t.enviadas} />
          <Indicador titulo="Rechazadas" valor={t.rechazadas} />
          <Indicador titulo="Escaladas" valor={t.escaladas} />
          <Indicador titulo="Tasa de aceptación" valor={t.tasa_aceptacion === null ? "—" : `${t.tasa_aceptacion} %`} />
          <Indicador titulo="Ganado" valor={usd(t.monto_ganado)} detalle={`de ${usd(t.monto_cotizado)} cotizado`} />
        </div>
        <div className="mb-6 grid grid-cols-12 gap-5">
          <Tarjeta className="col-span-12 lg:col-span-8">
            <TituloTarjeta titulo="Evolución" sub="Recibidas, enviadas y ganadas" />
            <div className="h-72 p-4"><ResponsiveContainer>
              <LineChart data={r.serie}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="periodo" fontSize={12} /><YAxis allowDecimals={false} fontSize={12} /><Tooltip /><Legend />
                <Line dataKey="recibidas" name="Recibidas" stroke="#94a3b8" strokeWidth={2} />
                <Line dataKey="enviadas" name="Enviadas" stroke="#2f5b8c" strokeWidth={2} />
                <Line dataKey="ganadas" name="Ganadas" stroke="#059669" strokeWidth={2} />
              </LineChart></ResponsiveContainer></div>
          </Tarjeta>
          <Tarjeta className="col-span-12 lg:col-span-4">
            <TituloTarjeta titulo="Por estado" />
            <div className="h-72 p-4"><ResponsiveContainer>
              <PieChart><Pie data={Object.entries(r.por_estado).map(([k, v]) => ({ name: ESTADOS[k]?.texto ?? k, value: v, k }))} dataKey="value" innerRadius={55} outerRadius={90}>
                {Object.keys(r.por_estado).map((k) => <Cell key={k} fill={COLOR[k] ?? "#cbd5e1"} />)}</Pie><Tooltip /><Legend /></PieChart>
            </ResponsiveContainer></div>
          </Tarjeta>
        </div>
        <div className="mb-6 grid grid-cols-12 gap-5">
          <Tarjeta className="col-span-12 lg:col-span-6">
            <TituloTarjeta titulo="Por cliente" />
            {r.por_cliente.length === 0 ? <Vacio texto="Sin datos." /> : <Tabla cab={["Cliente", "Cotiz.", "Ganadas", "Cotizado", "Ganado"]}>
              {r.por_cliente.map((c) => <tr key={c.cliente}><td className="px-4 py-2">{c.cliente}</td><td className="px-4">{c.cotizaciones}</td><td className="px-4">{c.ganadas}</td>
                <td className="px-4">{usd(c.monto_cotizado)}</td><td className="px-4">{usd(c.monto_ganado)}</td></tr>)}</Tabla>}
          </Tarjeta>
          <Tarjeta className="col-span-12 lg:col-span-6">
            <TituloTarjeta titulo="Servicios más cotizados" sub="Unidades" />
            <div className="h-72 p-4"><ResponsiveContainer>
              <BarChart data={r.por_servicio.slice(0, 8)} layout="vertical" margin={{ left: 20 }}><XAxis type="number" allowDecimals={false} fontSize={12} />
                <YAxis type="category" dataKey="servicio" width={220} fontSize={10} /><Tooltip /><Bar dataKey="unidades" fill="#2f5b8c" radius={[0, 4, 4, 0]} /></BarChart>
            </ResponsiveContainer></div>
          </Tarjeta>
        </div>
        <Tarjeta>
          <TituloTarjeta titulo="Detalle de cotizaciones" />
          <Tabla cab={["Número", "Fecha", "Cliente", "Canal", "Estado", "Total"]}>
            {r.cotizaciones.map((c) => <tr key={c.numero}><td className="px-4 py-2 font-medium">{c.numero}</td><td className="px-4">{fecha(c.fecha)}</td><td className="px-4">{c.empresa}</td>
              <td className="px-4">{c.canal}</td><td className="px-4"><Insignia tono={ESTADOS[c.estado]?.tono}>{ESTADOS[c.estado]?.texto ?? c.estado}</Insignia></td><td className="px-4">{usd(c.total)}</td></tr>)}
          </Tabla>
        </Tarjeta>
      </>)}
    </>
  );
}

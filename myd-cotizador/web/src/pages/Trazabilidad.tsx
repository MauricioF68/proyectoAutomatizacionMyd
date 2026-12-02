import { Encabezado } from "../components/Layout";
import { Indicador, Tabla, Tarjeta, TituloTarjeta, useDatos } from "../components/ui";
import { api } from "../lib/api";
import { fechaHora } from "../lib/utils";

type Ev = { id: number; numero?: string; evento: string; actor: string; fecha: string; detalle: Record<string, unknown> };
type Cal = { version?: string; casos?: number; composicion?: Record<string, number>; metricas?: Record<string, number>;
  nodos?: Record<string, { media_ms: number; p95_ms: number; pct_tiempo: number }> };
const NOMBRE: Record<string, string> = {
  exactitud_global: "Exactitud global", decision_correcta: "Decisión correcta", total_correcto: "Total correcto",
  escalamiento_correcto: "Escalamiento correcto", sin_envio_autonomo: "Sin envío autónomo", clasificador_exactitud: "Clasificador de correos",
  clasificador_sin_perdidas: "Solicitudes no perdidas", resultado_correcto: "Resultado correcto",
};

export default function Trazabilidad() {
  const ev = useDatos(() => api.get<Ev[]>("/eventos?limite=300"));
  const cal = useDatos(() => api.get<Cal>("/calidad"));
  const m = cal.datos?.metricas ?? {};
  return (
    <>
      <Encabezado titulo="Trazabilidad y calidad" sub={`Suite de evaluación ${cal.datos?.version ?? ""}: ${cal.datos?.casos ?? "—"} casos`} />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Object.entries(NOMBRE).filter(([k]) => k in m).map(([k, n]) => <Indicador key={k} titulo={n} valor={`${m[k]} %`} tono={m[k] >= 95 ? "text-emerald-700" : m[k] >= 85 ? "text-amber-700" : "text-red-700"} />)}
      </div>
      {cal.datos?.nodos && <Tarjeta className="mb-6"><TituloTarjeta titulo="Tiempo por paso del flujo" sub="Media y percentil 95 en milisegundos" />
        <Tabla cab={["Paso", "Media ms", "p95 ms", "% del tiempo"]}>{Object.entries(cal.datos.nodos).sort((a, b) => b[1].pct_tiempo - a[1].pct_tiempo).map(([k, v]) =>
          <tr key={k}><td className="px-4 py-2">{k}</td><td className="px-4">{v.media_ms.toFixed(1)}</td><td className="px-4">{v.p95_ms.toFixed(1)}</td><td className="px-4">{v.pct_tiempo.toFixed(1)} %</td></tr>)}</Tabla></Tarjeta>}
      <Tarjeta><TituloTarjeta titulo="Registro de eventos" sub="Últimos 300: quién hizo qué y cuándo" />
        <Tabla cab={["Fecha", "Cotización", "Evento", "Actor", "Detalle"]}>
          {ev.datos?.map((e) => <tr key={e.id}><td className="px-4 py-2 text-xs text-slate-500">{fechaHora(e.fecha)}</td><td className="px-4">{e.numero ?? "—"}</td>
            <td className="px-4 font-medium">{e.evento.replaceAll("_", " ")}</td><td className="px-4">{e.actor}</td>
            <td className="max-w-md truncate px-4 text-xs text-slate-500">{JSON.stringify(e.detalle)}</td></tr>)}
        </Tabla></Tarjeta>
    </>
  );
}

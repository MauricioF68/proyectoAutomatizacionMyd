// Bandeja de solicitudes: una fila por correo de cliente, con su estado de negocio y un único botón "Ver".
// Todas las acciones (ver cotización, editar precio, rechazar, trazabilidad, enviar) viven en el modal CasoModal.
import { Eye, RefreshCw, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import CasoModal, { type CasoFila } from "../components/CasoModal";
import { Encabezado } from "../components/Layout";
import { avisar, Boton, Entrada, Insignia, Tarjeta, useDatos, Vacio } from "../components/ui";
import { api, puede, sesion } from "../lib/api";
import { cn, fechaHora, usd } from "../lib/utils";

type Pestana = "solicitudes" | "por_revisar" | "aceptaciones" | "archivados";
const PESTANAS: { id: Pestana; texto: string; ayuda: string }[] = [
  { id: "solicitudes", texto: "Solicitudes", ayuda: "Pedidos de cotización de clientes" },
  { id: "por_revisar", texto: "Por revisar", ayuda: "Correos dudosos o con error: decide qué son" },
  { id: "aceptaciones", texto: "Aceptaciones", ayuda: "Clientes que aceptaron una cotización" },
  { id: "archivados", texto: "Archivados", ayuda: "Publicidad, avisos automáticos y rebotes; nunca se borran" },
];

export default function Bandeja() {
  const u = sesion.leer()?.usuario;
  const [params, setParams] = useSearchParams();
  const pestana = (params.get("pestana") as Pestana) || "solicitudes";
  const [todos, setTodos] = useState(false);
  const [buscar, setBuscar] = useState("");
  const [abierto, setAbierto] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const datos = useDatos(() => api.get<{ casos: CasoFila[]; contadores: Record<Pestana, number> }>(`/bandeja?pestana=${pestana}&todos=${todos}`),
    [pestana, todos]);

  const filas = useMemo(() => {
    const q = buscar.trim().toLowerCase();
    const l = datos.datos?.casos ?? [];
    return q ? l.filter((c) => [c.empresa, c.ruc, c.numero, c.remitente, c.asunto, c.pedido].some((x) => x?.toLowerCase().includes(q))) : l;
  }, [datos.datos, buscar]);
  const indice = filas.findIndex((c) => c.id === abierto);

  const revisar = async () => {
    setOcupado(true);
    try {
      const r = await api.post<unknown[]>("/correos/revisar");
      avisar(r.length ? `${r.length} correo(s) nuevo(s) procesado(s)` : "No hay correos nuevos", "blue");
      datos.recargar();
    } catch (e) { avisar((e as Error).message, "red"); } finally { setOcupado(false); }
  };
  const cambiarPestana = (p: Pestana) => { setParams(p === "solicitudes" ? {} : { pestana: p }); setAbierto(null); };
  const ayuda = PESTANAS.find((p) => p.id === pestana)?.ayuda;

  return (
    <>
      <Encabezado titulo="Solicitudes" sub="Cada correo de cliente es un caso. Nada sale al cliente sin tu aprobación.">
        {puede(u, "aprobador") && <Boton variante="secundario" cargando={ocupado} onClick={revisar}><RefreshCw size={16} /> Revisar bandeja ahora</Boton>}
      </Encabezado>

      <div className="mb-4 flex flex-wrap items-center gap-2 border-b border-slate-200">
        {PESTANAS.map((p) => {
          const n = datos.datos?.contadores?.[p.id] ?? 0;
          const alerta = p.id === "por_revisar" && n > 0;
          return (
            <button key={p.id} onClick={() => cambiarPestana(p.id)}
              className={cn("-mb-px flex items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium transition",
                pestana === p.id ? "border-marca-600 text-marca-700" : "border-transparent text-slate-500 hover:text-slate-800")}>
              {p.texto}
              <span className={cn("rounded-full px-2 py-0.5 text-xs", alerta ? "bg-amber-100 text-amber-800" : "bg-slate-100 text-slate-600")}>{n}</span>
            </button>
          );
        })}
      </div>

      <Tarjeta>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3">
          <p className="text-sm text-slate-500">{ayuda}</p>
          <div className="flex flex-wrap items-center gap-3">
            {pestana !== "archivados" && (
              <label className="flex items-center gap-2 text-sm text-slate-600">
                <input type="checkbox" className="h-4 w-4 accent-marca-600" checked={todos} onChange={(e) => setTodos(e.target.checked)} />
                Ver todo (incluye ya atendidos)
              </label>)}
            <div className="relative w-64">
              <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
              <Entrada className="pl-9" placeholder="Cliente, RUC o DT-26-…" value={buscar} onChange={(e) => setBuscar(e.target.value)} />
            </div>
          </div>
        </div>

        {datos.error && <p className="px-5 py-6 text-sm text-red-700">{datos.error}</p>}
        {!datos.datos && !datos.error && <Vacio texto="Cargando…" />}
        {datos.datos && filas.length === 0 && <Vacio texto={todos || pestana === "archivados" ? "No hay correos aquí." : "No hay nada pendiente aquí. Marca «Ver todo» para ver el resto."} />}

        {filas.length > 0 && (
          <>
            {/* Escritorio: tabla */}
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-sm">
                <thead><tr className="border-b border-slate-200 bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                  <th className="px-4 py-2.5 font-medium">Recibido</th><th className="px-4 py-2.5 font-medium">Cliente</th>
                  <th className="px-4 py-2.5 font-medium">Pedido</th><th className="px-4 py-2.5 font-medium">Estado</th>
                  <th className="px-4 py-2.5 text-right font-medium">Total</th><th className="px-4 py-2.5" />
                </tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {filas.map((c) => (
                    <tr key={c.id} onClick={() => setAbierto(c.id)} className={cn("cursor-pointer hover:bg-slate-50", c.requiere_accion && "font-medium")}>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">{fechaHora(c.recibido)}</td>
                      <td className="px-4 py-3">
                        <p className="text-slate-900">{c.empresa ?? c.remitente}</p>
                        <p className="text-xs font-normal text-slate-400">{c.ruc ? `RUC ${c.ruc}` : c.empresa ? c.remitente : c.asunto}</p>
                      </td>
                      <td className="max-w-xs px-4 py-3 font-normal text-slate-600">
                        {c.no_entregado_a?.length ? <>No se entregó a <b>{c.no_entregado_a.join(", ")}</b>{c.causa ? <span className="block text-xs text-slate-400">{c.pedido}</span> : null}</> : c.pedido}
                      </td>
                      <td className="px-4 py-3"><Insignia tono={c.tono}>{c.estado_texto}</Insignia></td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <p className="text-slate-900">{c.total ? usd(c.total) : "—"}</p>
                        <p className="text-xs font-normal text-slate-400">{c.numero ?? ""}</p>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Boton variante="secundario" onClick={(e) => { e.stopPropagation(); setAbierto(c.id); }}><Eye size={16} /> Ver</Boton>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {/* Móvil: tarjetas */}
            <ul className="divide-y divide-slate-100 md:hidden">
              {filas.map((c) => (
                <li key={c.id} className="flex items-start justify-between gap-3 px-4 py-3" onClick={() => setAbierto(c.id)}>
                  <div className="min-w-0">
                    <p className="truncate font-medium">{c.empresa ?? c.remitente}</p>
                    <p className="truncate text-xs text-slate-500">{c.pedido}</p>
                    <div className="mt-1 flex items-center gap-2"><Insignia tono={c.tono}>{c.estado_texto}</Insignia>
                      <span className="text-xs text-slate-500">{c.total ? usd(c.total) : ""}</span></div>
                  </div>
                  <Boton variante="secundario" className="shrink-0"><Eye size={16} /> Ver</Boton>
                </li>
              ))}
            </ul>
          </>
        )}
      </Tarjeta>

      {abierto && (
        <CasoModal id={abierto} cerrar={() => setAbierto(null)} alCambiar={datos.recargar}
          anterior={indice > 0 ? () => setAbierto(filas[indice - 1].id) : undefined}
          siguiente={indice >= 0 && indice < filas.length - 1 ? () => setAbierto(filas[indice + 1].id) : undefined}
          posicion={indice >= 0 ? `${indice + 1} de ${filas.length}` : ""} />
      )}
    </>
  );
}

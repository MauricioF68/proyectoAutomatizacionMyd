// Modal "Ver" de un caso de la bandeja. Abre en el mensaje del cliente; arriba se cambia de vista
// (cotización, editar precio, rechazar, trazabilidad, corregir datos) y abajo va la acción principal del estado.
// Reglas: los precios los calcula el motor (aquí solo se proponen precios de venta con motivo) y nada se envía
// sin un clic explícito de confirmación después de ver el PDF (invariantes 2, 3, 5 y 14).
import { ChevronLeft, ChevronRight, ClipboardEdit, FileText, History, Mail, PencilLine, Plus, Send, Trash2, X, XCircle } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, puede, sesion } from "../lib/api";
import { cn, fechaHora, usd } from "../lib/utils";
import { Area, Aviso, avisar, Boton, Entrada, Etiqueta, Insignia, Selector, useDatos, Vacio } from "./ui";

export type CasoFila = {
  id: string; recibido: string; remitente: string; asunto: string; tipo: string; confianza?: number; motivo_clasificacion?: string;
  estado: string; estado_texto: string; tono: string; requiere_accion: boolean; pestana: string; numero?: string | null;
  causa?: { numero: string; que: string; fecha: string } | null;
  empresa?: string | null; ruc?: string | null; pedido: string; total?: string | null; respuesta_id?: string | null; no_entregado_a?: string[];
};
type Item = { equipo: string; potencia?: string | null; servicio: string; cantidad: number };
type Linea = { id: string; nombre: string; cantidad: number; precio_lista: string; precio_venta: string; tipo?: string; incluye?: string[] };
type Cotizacion = {
  numero: string; estado: string; decision: string; motivo: string; empresa?: string; ruc?: string; lineas: Linea[];
  totales?: { subtotal: string; igv: string; total: string }; alertas?: string[]; observaciones?: string; remitente?: string;
};
type Respuesta = { id: string; motivo: string; destino: string; asunto: string; cuerpo: string };
type Evento = { evento: string; actor: string; fecha: string; detalle: Record<string, unknown> };
type Caso = CasoFila & {
  cuerpo: string; entendido?: { empresa?: string; ruc?: string; ciudad?: string; urgente?: boolean; items?: Item[]; observaciones?: string } | null;
  cotizacion?: Cotizacion | null; respuesta?: Respuesta | null; eventos: Evento[]; no_entregado?: boolean;
  rebotes?: { direccion: string; que: string; fecha: string }[];
  resultado?: { resultado?: string; mensaje?: string; error?: string };
};
type Vista = "mensaje" | "cotizacion" | "editar" | "rechazar" | "trazabilidad" | "enviar" | "completar" | "atender";

const EQUIPOS = { variador: "Variador de frecuencia", tablero: "Tablero eléctrico", motor: "Motor eléctrico", arrancador: "Arrancador suave",
  plc: "PLC", banco_condensadores: "Banco de condensadores" };
const SERVICIOS = { preventivo: "Mantenimiento preventivo", correctivo: "Mantenimiento correctivo", diagnostico: "Diagnóstico técnico",
  instalacion: "Instalación y puesta en marcha", termografia: "Inspección termográfica" };
const CIUDADES = ["guadalupe", "pacasmayo", "chepén", "trujillo", "chiclayo", "cajamarca", "piura", "lima", "arequipa"];
const MOTIVO_RESPUESTA: Record<string, string> = { pedir_datos: "Pedido de datos al cliente", duplicado: "Aviso de cotización ya enviada",
  rechazo: "Aviso de rechazo al cliente" };

const sinPrefijo = (m: string) => m.replace(/^Revisión (completa|rápida):\s*/i, "");

type Props = { id: string; cerrar: () => void; alCambiar: () => void; anterior?: () => void; siguiente?: () => void; posicion: string };

export default function CasoModal({ id, cerrar, alCambiar, anterior, siguiente, posicion }: Props) {
  const u = sesion.leer()?.usuario;
  const aprobador = puede(u, "aprobador");
  const { datos: c, recargar, error } = useDatos(() => api.get<Caso>(`/bandeja/${id}`), [id]);
  const [vista, setVista] = useState<Vista>("mensaje");
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => { setVista("mensaje"); }, [id]);
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName)) return;
      if (e.key === "Escape") cerrar();
      if (e.key === "ArrowLeft" && anterior) anterior();
      if (e.key === "ArrowRight" && siguiente) siguiente();
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [cerrar, anterior, siguiente]);

  const accion = async (fn: () => Promise<{ mensaje?: string } | unknown>, ok: string, vistaFinal: Vista = "mensaje") => {
    setOcupado(true);
    try {
      const r = (await fn()) as { mensaje?: string; resultado?: string };
      avisar(r?.mensaje ?? ok, r?.resultado === "error_envio" ? "red" : "green");
      recargar(); alCambiar(); setVista(vistaFinal);
    } catch (e) { avisar((e as Error).message, "red"); } finally { setOcupado(false); }
  };

  const cot = c?.cotizacion ?? null;
  const borrador = cot?.estado === "borrador";
  const corregible = aprobador && c && c.tipo === "solicitud" && (!cot || borrador) &&
    ["por_aprobar", "falta_informacion", "escalada", "duplicada", "en_proceso", "pedido_datos_enviado"].includes(c.estado);

  return (
    <div className="fixed inset-0 z-40 flex items-stretch justify-center bg-slate-900/40 md:items-center md:p-4" onClick={cerrar}>
      <div className="flex max-h-screen w-full max-w-5xl flex-col bg-white shadow-xl md:max-h-[92vh] md:rounded-xl" onClick={(e) => e.stopPropagation()}>
        {/* Cabecera */}
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="truncate text-lg font-semibold">{c ? `${cot ? cot.numero + " · " : ""}${c.empresa ?? c.remitente}` : "Cargando…"}</h3>
              {c && <Insignia tono={c.tono}>{c.estado_texto}</Insignia>}
            </div>
            {c && <p className="mt-0.5 text-sm text-slate-500">{c.ruc ? `RUC ${c.ruc} · ` : ""}{c.remitente} · {fechaHora(c.recibido)}</p>}
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <span className="mr-1 hidden text-xs text-slate-400 sm:inline">{posicion}</span>
            <Boton variante="fantasma" disabled={!anterior} onClick={anterior} title="Anterior (←)"><ChevronLeft size={18} /></Boton>
            <Boton variante="fantasma" disabled={!siguiente} onClick={siguiente} title="Siguiente (→)"><ChevronRight size={18} /></Boton>
            <Boton variante="fantasma" onClick={cerrar} title="Cerrar (Esc)"><X size={18} /></Boton>
          </div>
        </div>

        {/* Botones de vista */}
        {c && (
          <div className="flex flex-wrap gap-2 border-b border-slate-100 bg-slate-50 px-5 py-2.5">
            <BotonVista activo={vista === "mensaje"} onClick={() => setVista("mensaje")}><Mail size={15} /> Mensaje</BotonVista>
            {cot && <BotonVista activo={vista === "cotizacion" || vista === "enviar"} onClick={() => setVista("cotizacion")}><FileText size={15} /> Ver cotización</BotonVista>}
            {borrador && aprobador && <BotonVista activo={vista === "editar"} onClick={() => setVista("editar")}><PencilLine size={15} /> Editar precio</BotonVista>}
            {borrador && aprobador && <BotonVista activo={vista === "rechazar"} onClick={() => setVista("rechazar")} peligro><XCircle size={15} /> Rechazar</BotonVista>}
            {corregible && <BotonVista activo={vista === "completar"} onClick={() => setVista("completar")}><ClipboardEdit size={15} /> {cot ? "Corregir datos" : "Completar datos y cotizar"}</BotonVista>}
            <BotonVista activo={vista === "trazabilidad"} onClick={() => setVista("trazabilidad")}><History size={15} /> Ver trazabilidad</BotonVista>
          </div>
        )}

        {/* Cuerpo */}
        <div className="flex-1 overflow-y-auto px-5 py-5">
          {error && <Aviso tono="red">{error}</Aviso>}
          {!c && !error && <Vacio texto="Cargando…" />}
          {c && vista === "mensaje" && <VistaMensaje c={c} admin={u?.rol === "administrador"} aprobador={aprobador} ocupado={ocupado} accion={accion} />}
          {c && cot && vista === "cotizacion" && <VistaCotizacion cot={cot} />}
          {c && cot && vista === "editar" && <VistaEditar cot={cot} ocupado={ocupado} cancelar={() => setVista("cotizacion")}
            guardar={(precios, motivo) => accion(() => api.post(`/cotizaciones/${cot.numero}/revision`, { aprobado: false, precios, feedback: motivo }),
              "Precios actualizados; la cotización se recalculó", "cotizacion")} />}
          {c && cot && vista === "rechazar" && <VistaRechazar cot={cot} ocupado={ocupado} cancelar={() => setVista("mensaje")}
            rechazar={(motivo) => accion(() => api.post(`/cotizaciones/${cot.numero}/revision`, { aprobado: false, feedback: motivo }),
              "Cotización rechazada. El aviso al cliente queda por aprobar.")} />}
          {c && cot && vista === "enviar" && <VistaEnviar c={c} cot={cot} ocupado={ocupado} cancelar={() => setVista("cotizacion")}
            enviar={(comentario) => accion(() => api.post(`/cotizaciones/${cot.numero}/revision`, { aprobado: true, feedback: comentario }),
              "Cotización enviada")} />}
          {c && vista === "trazabilidad" && <VistaTrazabilidad eventos={c.eventos} />}
          {c && vista === "completar" && <VistaCompletar c={c} ocupado={ocupado} cancelar={() => setVista("mensaje")}
            guardar={(d) => accion(() => api.post(`/bandeja/${c.id}/completar`, d), "Datos guardados; se generó la cotización")} />}
          {c && vista === "atender" && <VistaAtender ocupado={ocupado} cancelar={() => setVista("mensaje")}
            guardar={(nota) => accion(() => api.post(`/bandeja/${c.id}/atendido`, { nota }), "Caso marcado como atendido")} />}
        </div>

        {/* Pie: acción principal según el estado */}
        {c && aprobador && !["editar", "rechazar", "enviar", "completar", "atender"].includes(vista) && (
          <Pie c={c} ocupado={ocupado} setVista={setVista} accion={accion} />
        )}
      </div>
    </div>
  );
}

const BotonVista = ({ activo, peligro, onClick, children }: { activo: boolean; peligro?: boolean; onClick: () => void; children: ReactNode }) => (
  <button onClick={onClick} className={cn("inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition",
    activo ? "bg-white text-marca-700 shadow-sm ring-1 ring-slate-200" : peligro ? "text-red-700 hover:bg-red-50" : "text-slate-600 hover:bg-white")}>
    {children}
  </button>
);

type Accion = (fn: () => Promise<unknown>, ok: string, vistaFinal?: Vista) => Promise<void>;

function Pie({ c, ocupado, setVista, accion }: { c: Caso; ocupado: boolean; setVista: (v: Vista) => void; accion: Accion }) {
  const reclasificar = (tipo: string, ok: string) => accion(() => api.post(`/correos/${c.id}/reclasificar`, { tipo }), ok);
  let botones: ReactNode = null;
  if (c.estado === "por_aprobar") {
    botones = <Boton variante="exito" onClick={() => setVista("enviar")}><Send size={16} /> Revisar y enviar</Boton>;
  } else if (c.estado === "dudoso") {
    botones = <>
      <Boton variante="secundario" cargando={ocupado} onClick={() => reclasificar("no_relacionado", "Archivado como no relacionado")}>No es de trabajo</Boton>
      <Boton variante="secundario" cargando={ocupado} onClick={() => reclasificar("aceptacion", "Derivado como aceptación")}>Es aceptación</Boton>
      <Boton cargando={ocupado} onClick={() => reclasificar("solicitud", "Derivado como solicitud")}>Es solicitud</Boton>
    </>;
  } else if (c.estado === "error") {
    botones = <>
      <Boton variante="secundario" cargando={ocupado} onClick={() => reclasificar("no_relacionado", "Archivado como no relacionado")}>No es de trabajo</Boton>
      <Boton cargando={ocupado} onClick={() => reclasificar(c.tipo === "aceptacion" ? "aceptacion" : "solicitud", "Correo reprocesado")}>Reintentar</Boton>
    </>;
  } else if (c.estado === "archivado") {
    botones = <>
      <Boton variante="secundario" cargando={ocupado} onClick={() => reclasificar("aceptacion", "Rescatado como aceptación")}>Es aceptación</Boton>
      <Boton cargando={ocupado} onClick={() => reclasificar("solicitud", "Rescatado como solicitud")}>Rescatar como solicitud</Boton>
    </>;
  } else if (c.estado === "escalada") {
    botones = <>
      <Boton variante="secundario" onClick={() => setVista("atender")}>Marcar como atendida</Boton>
      <Boton onClick={() => setVista("completar")}>Completar datos y cotizar</Boton>
    </>;
  } else if (c.estado === "falta_informacion") {
    botones = <Boton variante="secundario" onClick={() => setVista("atender")}>Marcar como atendida</Boton>;
  } else if (c.estado === "aceptada") {
    botones = <Link to="/agenda" className="inline-flex items-center gap-2 rounded-lg bg-marca-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-marca-700">Confirmar visita en Agenda</Link>;
  }
  if (!botones) return null;
  return <div className="flex flex-wrap justify-end gap-2 border-t border-slate-100 bg-white px-5 py-3">{botones}</div>;
}

function VistaMensaje({ c, admin, aprobador, ocupado, accion }: { c: Caso; admin: boolean; aprobador: boolean; ocupado: boolean; accion: Accion }) {
  const e = c.entendido;
  const falta = (v: unknown) => (v === null || v === undefined || v === "" ? <span className="font-medium text-red-600">falta</span> : String(v));
  return (
    <div className="space-y-5">
      {c.no_entregado && <Aviso tono="red">Llegó un rebote: el correo enviado a {c.remitente} no se entregó. Verifica la dirección con el cliente.</Aviso>}
      {c.no_entregado_a?.length ? <Aviso tono="red">Rebote de envío: no se pudo entregar a <b>{c.no_entregado_a.join(", ")}</b>
        {c.causa ? <> ({c.causa.que} de {c.causa.numero}, {fechaHora(c.causa.fecha)})</> : null}. Corrige ese correo (técnico o cliente) para próximos envíos.</Aviso> : null}
      {c.rebotes?.map((r, i) => <Aviso key={i} tono="red">No entregado: {r.que} a <b>{r.direccion}</b> ({fechaHora(r.fecha)}). Verifica esa dirección.</Aviso>)}
      {c.resultado?.error && <Aviso tono="red">Error al procesar: {c.resultado.error}</Aviso>}
      {c.cotizacion?.motivo && c.estado === "por_aprobar" && <Aviso tono={c.cotizacion.decision === "BORRADOR_RAPIDO" ? "green" : "amber"}>
        <b>{c.cotizacion.decision === "BORRADOR_RAPIDO" ? "Revisión rápida" : "Revisión completa"}:</b> {sinPrefijo(c.cotizacion.motivo)}</Aviso>}
      {c.estado === "escalada" && <Aviso tono="red"><b>Escalada:</b> {c.resultado?.mensaje ?? "requiere evaluación técnica"}. No se calcula precio (obra, metrado o fuera de catálogo).</Aviso>}

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-lg border border-slate-200">
          <h4 className="border-b border-slate-100 px-4 py-2.5 text-sm font-semibold">{c.tipo === "solicitud" || c.tipo === "aceptacion" ? "Lo que pidió el cliente" : "Correo recibido"}</h4>
          <div className="space-y-1 px-4 py-3 text-sm">
            <p><span className="text-slate-500">De:</span> {c.remitente}</p>
            <p><span className="text-slate-500">Asunto:</span> {c.asunto}</p>
            {/* El texto del cliente es dato: se muestra como texto plano, nunca como HTML (invariante 10). */}
            <p className="mt-3 max-h-72 overflow-y-auto overflow-x-hidden whitespace-pre-wrap rounded bg-slate-50 p-3 text-slate-700 [overflow-wrap:anywhere]">{c.cuerpo}</p>
          </div>
        </section>
        <section className="rounded-lg border border-slate-200">
          <h4 className="border-b border-slate-100 px-4 py-2.5 text-sm font-semibold">Lo que entendió el sistema</h4>
          {e ? (
            <div className="space-y-3 px-4 py-3 text-sm">
              <dl className="grid grid-cols-3 gap-y-1.5">
                <dt className="text-slate-500">Empresa</dt><dd className="col-span-2">{falta(e.empresa)}</dd>
                <dt className="text-slate-500">RUC</dt><dd className="col-span-2">{falta(e.ruc)}</dd>
                <dt className="text-slate-500">Ciudad</dt><dd className="col-span-2 capitalize">{falta(e.ciudad)}</dd>
                <dt className="text-slate-500">Urgente</dt><dd className="col-span-2">{e.urgente ? "Sí" : "No"}</dd>
              </dl>
              {e.items?.length ? (
                <table className="w-full text-sm">
                  <thead><tr className="border-b text-left text-xs uppercase text-slate-500"><th className="py-1">Equipo</th><th>Servicio</th><th>Potencia</th><th className="text-right">Cant.</th></tr></thead>
                  <tbody>{e.items.map((i, k) => (
                    <tr key={k} className="border-b border-slate-50"><td className="py-1.5">{EQUIPOS[i.equipo as keyof typeof EQUIPOS] ?? i.equipo}</td>
                      <td>{SERVICIOS[i.servicio as keyof typeof SERVICIOS] ?? i.servicio}</td><td>{i.potencia ?? "—"}</td><td className="text-right">{i.cantidad}</td></tr>))}
                  </tbody>
                </table>
              ) : <p className="font-medium text-red-600">No identificó equipos.</p>}
              {e.observaciones && <p className="text-xs text-amber-700">{e.observaciones}</p>}
            </div>
          ) : <p className="px-4 py-6 text-sm text-slate-500">{c.tipo === "solicitud" ? "No hay datos extraídos para este correo." : "No aplica para este tipo de correo."}</p>}
        </section>
      </div>

      {c.respuesta && <RespuestaPropuesta r={c.respuesta} aprobador={aprobador} ocupado={ocupado} accion={accion} />}

      {admin && c.confianza !== undefined && (
        <p className="text-xs text-slate-400">ⓘ Clasificado por el modelo como «{c.tipo}» con confianza {Number(c.confianza).toFixed(2)}. {c.motivo_clasificacion}</p>
      )}
    </div>
  );
}

function RespuestaPropuesta({ r, aprobador, ocupado, accion }: { r: Respuesta; aprobador: boolean; ocupado: boolean; accion: Accion }) {
  const [cuerpo, setCuerpo] = useState(r.cuerpo);
  const [confirmar, setConfirmar] = useState(false);
  useEffect(() => { setCuerpo(r.cuerpo); setConfirmar(false); }, [r.id, r.cuerpo]);
  return (
    <section className="rounded-lg border border-amber-200 bg-amber-50/40">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-100 px-4 py-2.5">
        <h4 className="text-sm font-semibold">{MOTIVO_RESPUESTA[r.motivo] ?? "Respuesta al cliente"} · por aprobar</h4>
        <span className="text-xs text-slate-500">Para: {r.destino} · {r.asunto}</span>
      </div>
      <div className="space-y-3 p-4">
        <Area rows={7} value={cuerpo} onChange={(e) => setCuerpo(e.target.value)} disabled={!aprobador} />
        {aprobador && (confirmar ? (
          <Aviso tono="amber">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>Se enviará este texto a <b>{r.destino}</b>. ¿Confirmas?</span>
              <span className="flex gap-2">
                <Boton variante="secundario" onClick={() => setConfirmar(false)}>Volver</Boton>
                <Boton variante="exito" cargando={ocupado} onClick={() => accion(() => api.post(`/respuestas/${r.id}`, { aprobado: true, cuerpo }), `Respuesta enviada a ${r.destino}`)}>Confirmar envío</Boton>
              </span>
            </div>
          </Aviso>
        ) : (
          <div className="flex justify-end gap-2">
            <Boton variante="secundario" cargando={ocupado} onClick={() => accion(() => api.post(`/respuestas/${r.id}`, { aprobado: false }), "Respuesta descartada")}><Trash2 size={15} /> Descartar</Boton>
            <Boton variante="exito" onClick={() => setConfirmar(true)}><Send size={15} /> {r.motivo === "pedir_datos" ? "Enviar pedido de datos" : "Enviar aviso"}</Boton>
          </div>
        ))}
      </div>
    </section>
  );
}

function TablaLineas({ cot, precios, setPrecios }: { cot: Cotizacion; precios?: Record<string, string>; setPrecios?: (p: Record<string, string>) => void }) {
  return (
    <table className="w-full text-sm">
      <thead><tr className="border-y border-slate-200 bg-slate-50 text-left text-xs uppercase text-slate-500">
        <th className="px-3 py-2">Descripción</th><th className="px-3 py-2 text-right">Cant.</th><th className="px-3 py-2 text-right">P. lista</th>
        <th className="px-3 py-2 text-right">P. venta</th><th className="px-3 py-2 text-right">Importe</th></tr></thead>
      <tbody className="divide-y divide-slate-100">
        {cot.lineas.map((l) => {
          const servicio = (l.tipo ?? "servicio") === "servicio";
          const pv = precios?.[l.id] ?? l.precio_venta;
          const distinto = servicio && Number(pv) !== Number(l.precio_lista);
          return (
            <tr key={l.id} className={servicio ? "" : "bg-slate-50/60 text-slate-600"}>
              <td className="px-3 py-2.5"><p className="font-medium">{l.nombre}</p>{servicio && <p className="text-xs text-slate-400">{l.id}</p>}</td>
              <td className="px-3 text-right">{l.cantidad}</td>
              <td className="px-3 text-right">{servicio ? Number(l.precio_lista).toFixed(2) : ""}</td>
              <td className="px-3 text-right">{servicio && setPrecios
                ? <Entrada type="number" step="0.01" min="0" className={cn("ml-auto w-28 text-right", distinto && "border-amber-400")} value={pv}
                    onChange={(e) => setPrecios({ ...precios, [l.id]: e.target.value })} />
                : <span className={cn(distinto && "font-medium text-amber-700")}>{Number(l.precio_venta).toFixed(2)}</span>}</td>
              <td className="px-3 text-right font-medium">{(Number(l.precio_venta) * l.cantidad).toFixed(2)}</td>
            </tr>
          );
        })}
      </tbody>
      {cot.totales && (
        <tfoot>
          <tr><td colSpan={4} className="px-3 pt-3 text-right text-slate-500">Subtotal</td><td className="px-3 pt-3 text-right">{usd(cot.totales.subtotal)}</td></tr>
          <tr><td colSpan={4} className="px-3 text-right text-slate-500">IGV 18 %</td><td className="px-3 text-right">{usd(cot.totales.igv)}</td></tr>
          <tr><td colSpan={4} className="px-3 pb-2 text-right font-semibold">Total</td><td className="px-3 pb-2 text-right text-lg font-semibold">{usd(cot.totales.total)}</td></tr>
        </tfoot>
      )}
    </table>
  );
}

function VistaPdf({ numero }: { numero: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let vivo = true; let creada: string | null = null;
    api.archivo(`/cotizaciones/${numero}/pdf`).then((u) => { creada = u; if (vivo) setUrl(u); }).catch((e) => vivo && setError(e.message));
    return () => { vivo = false; if (creada) URL.revokeObjectURL(creada); };
  }, [numero]);
  if (error) return <Aviso tono="red">No se pudo generar la vista previa: {error}</Aviso>;
  if (!url) return <Vacio texto="Generando la vista previa del PDF…" />;
  return (
    <div className="space-y-1">
      <iframe src={url} className="h-[60vh] w-full rounded border" title={`Vista previa ${numero}`} />
      <a href={url} target="_blank" rel="noreferrer" className="text-xs text-marca-600 underline">¿No se ve? Abrir el PDF en una pestaña nueva</a>
    </div>
  );
}

function VistaCotizacion({ cot }: { cot: Cotizacion }) {
  const [pdf, setPdf] = useState(false);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-500">{cot.numero} · {cot.empresa ?? "Sin empresa"} · <Insignia tono={cot.decision === "BORRADOR_RAPIDO" ? "green" : "amber"}>
          {cot.decision === "BORRADOR_RAPIDO" ? "Revisión rápida" : "Revisión completa"}</Insignia></p>
        <Boton variante="secundario" onClick={() => setPdf(!pdf)}><FileText size={16} /> {pdf ? "Ver tabla" : "Vista previa PDF"}</Boton>
      </div>
      {cot.motivo && <Aviso tono="amber">{sinPrefijo(cot.motivo)}</Aviso>}
      {cot.alertas?.map((a) => <Aviso key={a} tono="red">{a}</Aviso>)}
      {pdf ? <VistaPdf numero={cot.numero} /> : <TablaLineas cot={cot} />}
    </div>
  );
}

function VistaEditar({ cot, ocupado, cancelar, guardar }: { cot: Cotizacion; ocupado: boolean; cancelar: () => void; guardar: (p: Record<string, string>, motivo: string) => void }) {
  const [precios, setPrecios] = useState<Record<string, string>>({});
  const [motivo, setMotivo] = useState("");
  const cambios = Object.fromEntries(Object.entries(precios).filter(([id, v]) => v !== "" && Number(v) >= 0 &&
    Number(v) !== Number(cot.lineas.find((l) => l.id === id)?.precio_venta)));
  const hay = Object.keys(cambios).length > 0;
  return (
    <div className="space-y-4">
      <Aviso tono="blue">Cambia el precio de venta de los servicios. Recargos, descuentos, IGV y total los recalcula el sistema al guardar.</Aviso>
      <TablaLineas cot={cot} precios={precios} setPrecios={setPrecios} />
      <div><Etiqueta>Motivo del cambio (obligatorio; queda en la trazabilidad)</Etiqueta>
        <Entrada value={motivo} onChange={(e) => setMotivo(e.target.value)} placeholder="Ej.: cliente frecuente, negociado con gerencia" /></div>
      <div className="flex justify-end gap-2">
        <Boton variante="secundario" onClick={cancelar}>Cancelar</Boton>
        <Boton cargando={ocupado} disabled={!hay || motivo.trim().length < 3} onClick={() => guardar(cambios, motivo.trim())}>Guardar y recalcular</Boton>
      </div>
    </div>
  );
}

function VistaRechazar({ cot, ocupado, cancelar, rechazar }: { cot: Cotizacion; ocupado: boolean; cancelar: () => void; rechazar: (m: string) => void }) {
  const [motivo, setMotivo] = useState("");
  return (
    <div className="space-y-4">
      <Aviso tono="amber">Se rechazará {cot.numero} ({usd(cot.totales?.total)}). Al cliente no se le envía nada todavía:
        el aviso de rechazo quedará para que lo revises y decidas si se envía o se descarta.</Aviso>
      <div><Etiqueta>Motivo del rechazo (obligatorio)</Etiqueta><Area rows={3} value={motivo} onChange={(e) => setMotivo(e.target.value)} /></div>
      <div className="flex justify-end gap-2">
        <Boton variante="secundario" onClick={cancelar}>Cancelar</Boton>
        <Boton variante="peligro" cargando={ocupado} disabled={motivo.trim().length < 3} onClick={() => rechazar(motivo.trim())}>Confirmar rechazo</Boton>
      </div>
    </div>
  );
}

function VistaEnviar({ c, cot, ocupado, cancelar, enviar }: { c: Caso; cot: Cotizacion; ocupado: boolean; cancelar: () => void; enviar: (comentario: string) => void }) {
  const [comentario, setComentario] = useState("");
  const destino = cot.remitente ?? c.remitente;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 rounded-lg bg-slate-50 p-4 text-sm sm:grid-cols-3">
        <div><p className="text-xs text-slate-500">Para</p><p className="font-medium">{destino ?? "sin correo (se registra como enviada)"}</p></div>
        <div><p className="text-xs text-slate-500">Adjunto</p><p className="font-medium">{cot.numero}.pdf</p></div>
        <div><p className="text-xs text-slate-500">Total con IGV</p><p className="text-lg font-semibold">{usd(cot.totales?.total)}</p></div>
      </div>
      {cot.alertas?.map((a) => <Aviso key={a} tono="red">{a}</Aviso>)}
      <p className="text-sm text-slate-600">Revisa el PDF exacto que recibirá el cliente:</p>
      <VistaPdf numero={cot.numero} />
      <div><Etiqueta>Comentario interno (opcional)</Etiqueta><Entrada value={comentario} onChange={(e) => setComentario(e.target.value)} /></div>
      <div className="flex justify-end gap-2">
        <Boton variante="secundario" onClick={cancelar}>Volver</Boton>
        <Boton variante="exito" cargando={ocupado} onClick={() => enviar(comentario)}><Send size={16} /> Confirmar y enviar</Boton>
      </div>
    </div>
  );
}

function VistaTrazabilidad({ eventos }: { eventos: Evento[] }) {
  if (!eventos.length) return <Vacio texto="Sin eventos registrados." />;
  return (
    <ol className="relative space-y-4 border-l border-slate-200 pl-5">
      {eventos.map((e, i) => (
        <li key={i}>
          <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border-2 border-white bg-marca-500" />
          <p className="text-sm"><b className="font-medium">{e.evento.replaceAll("_", " ")}</b> <span className="text-slate-500">· {e.actor}</span></p>
          <p className="text-xs text-slate-400">{fechaHora(e.fecha)}</p>
          {resumenDetalle(e.detalle) && <p className="mt-0.5 text-xs text-slate-500">{resumenDetalle(e.detalle)}</p>}
        </li>
      ))}
    </ol>
  );
}

function resumenDetalle(d: Record<string, unknown>): string {
  const claves = ["decision", "motivo", "feedback", "destino", "tipo", "faltan", "oc", "agenda", "nota", "anterior", "nuevo"];
  return claves.filter((k) => d[k] !== undefined && d[k] !== null && d[k] !== "").map((k) => `${k}: ${String(d[k])}`).join(" · ").slice(0, 240);
}

function VistaCompletar({ c, ocupado, cancelar, guardar }: { c: Caso; ocupado: boolean; cancelar: () => void; guardar: (d: unknown) => void }) {
  const e = c.entendido ?? {};
  const [empresa, setEmpresa] = useState(e.empresa ?? c.empresa ?? "");
  const [ruc, setRuc] = useState(e.ruc ?? c.ruc ?? "");
  const [ciudad, setCiudad] = useState(e.ciudad ?? "");
  const [urgente, setUrgente] = useState(!!e.urgente);
  const [items, setItems] = useState<Item[]>(e.items?.length ? e.items.map((i) => ({ ...i, potencia: i.potencia ?? "" })) : [{ equipo: "tablero", servicio: "preventivo", potencia: "", cantidad: 1 }]);
  const cambiar = (k: number, campo: keyof Item, v: string | number) => setItems(items.map((i, j) => (j === k ? { ...i, [campo]: v } : i)));
  const valido = /^\d{11}$/.test(ruc) && items.length > 0;
  return (
    <div className="space-y-4">
      <Aviso tono="blue">{c.cotizacion ? "Corrige lo que entendió el sistema. La cotización actual se reemplaza por una nueva (sin escribir al cliente) y vuelve a esperar tu aprobación."
        : "Completa los datos que faltan (por ejemplo, si el cliente los dio por teléfono). El sistema cotiza con el catálogo y la cotización espera tu aprobación; el pedido de datos pendiente se descarta."}</Aviso>
      <div className="grid gap-3 sm:grid-cols-2">
        <div><Etiqueta>Empresa</Etiqueta><Entrada value={empresa} onChange={(x) => setEmpresa(x.target.value)} /></div>
        <div><Etiqueta>RUC (11 dígitos)</Etiqueta><Entrada value={ruc} inputMode="numeric" maxLength={11} onChange={(x) => setRuc(x.target.value.replace(/\D/g, ""))} /></div>
        <div><Etiqueta>Ciudad</Etiqueta><Entrada list="ciudades-myd" value={ciudad} onChange={(x) => setCiudad(x.target.value.toLowerCase())} />
          <datalist id="ciudades-myd">{CIUDADES.map((x) => <option key={x} value={x} />)}</datalist></div>
        <label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-marca-600" checked={urgente} onChange={(x) => setUrgente(x.target.checked)} /> Atención urgente</label>
      </div>
      <div className="space-y-2">
        <Etiqueta>Equipos</Etiqueta>
        {items.map((i, k) => (
          <div key={k} className="grid grid-cols-12 gap-2">
            <Selector className="col-span-12 sm:col-span-4" value={i.equipo} onChange={(x) => cambiar(k, "equipo", x.target.value)}>
              {Object.entries(EQUIPOS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</Selector>
            <Selector className="col-span-12 sm:col-span-4" value={i.servicio} onChange={(x) => cambiar(k, "servicio", x.target.value)}>
              {Object.entries(SERVICIOS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</Selector>
            <Entrada className="col-span-5 sm:col-span-2" placeholder="45kw" value={i.potencia ?? ""} onChange={(x) => cambiar(k, "potencia", x.target.value)} />
            <Entrada className="col-span-5 sm:col-span-1" type="number" min={1} max={50} value={i.cantidad} onChange={(x) => cambiar(k, "cantidad", Number(x.target.value) || 1)} />
            <Boton variante="fantasma" className="col-span-2 sm:col-span-1" onClick={() => setItems(items.filter((_, j) => j !== k))} disabled={items.length === 1}><Trash2 size={15} /></Boton>
          </div>
        ))}
        <Boton variante="fantasma" onClick={() => setItems([...items, { equipo: "variador", servicio: "preventivo", potencia: "", cantidad: 1 }])}><Plus size={15} /> Agregar equipo</Boton>
      </div>
      <div className="flex justify-end gap-2">
        <Boton variante="secundario" onClick={cancelar}>Cancelar</Boton>
        <Boton cargando={ocupado} disabled={!valido} onClick={() => guardar({ empresa, ruc, ciudad: ciudad || null, urgente,
          items: items.map((i) => ({ ...i, potencia: i.potencia?.trim() ? i.potencia.trim().toLowerCase().replace(/\s+/g, "") : null })) })}>
          {c.cotizacion ? "Guardar y volver a cotizar" : "Guardar y cotizar"}</Boton>
      </div>
    </div>
  );
}

function VistaAtender({ ocupado, cancelar, guardar }: { ocupado: boolean; cancelar: () => void; guardar: (nota: string) => void }) {
  const [nota, setNota] = useState("");
  return (
    <div className="space-y-4">
      <Aviso tono="blue">Úsalo cuando el caso se resolvió fuera del sistema (por teléfono, visita técnica, ingeniería). No se envía nada al cliente.</Aviso>
      <div><Etiqueta>¿Cómo se atendió? (queda en la trazabilidad)</Etiqueta><Area rows={3} value={nota} onChange={(e) => setNota(e.target.value)} /></div>
      <div className="flex justify-end gap-2">
        <Boton variante="secundario" onClick={cancelar}>Cancelar</Boton>
        <Boton cargando={ocupado} disabled={nota.trim().length < 3} onClick={() => guardar(nota.trim())}>Marcar como atendida</Boton>
      </div>
    </div>
  );
}

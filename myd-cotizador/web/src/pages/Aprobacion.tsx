import { FileText, Plus, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Encabezado } from "../components/Layout";
import { Area, Aviso, avisar, Boton, Entrada, Etiqueta, Insignia, Modal, Selector, Tarjeta, TituloTarjeta, useDatos, Vacio } from "../components/ui";
import { api, puede, sesion } from "../lib/api";
import { cn, ESTADOS, fecha, fechaHora, usd } from "../lib/utils";

type Linea = { id: string; nombre: string; cantidad: number; precio_lista: string; precio_venta: string; tipo?: string; incluye: string[] };
type Cot = {
  numero: string; empresa: string; ruc: string; estado: string; decision: string; motivo: string; fecha: string; canal: string;
  remitente?: string; texto?: string; lineas: Linea[]; totales: { subtotal: string; igv: string; total: string }; alertas: string[];
  observaciones?: string; eventos?: { evento: string; actor: string; fecha: string; detalle: Record<string, unknown> }[];
};

export default function Aprobacion() {
  const { numero } = useParams();
  const ir = useNavigate();
  const [estado, setEstado] = useState("");
  const [buscar, setBuscar] = useState("");
  const lista = useDatos(() => api.get<Cot[]>(`/cotizaciones${estado ? `?estado=${estado}` : ""}`), [estado]);
  const [nueva, setNueva] = useState(false);
  useEffect(() => {
    if (!numero && lista.datos?.length) ir(`/aprobacion/${lista.datos[0].numero}`, { replace: true });
  }, [numero, lista.datos, ir]);
  return (
    <>
      <Encabezado titulo="Histórico de cotizaciones" sub="Busca cualquier cotización. El trabajo diario se hace en Solicitudes.">
        <Boton variante="secundario" onClick={() => setNueva(true)}><Plus size={16} /> Nueva solicitud</Boton>
      </Encabezado>
      <div className="grid grid-cols-12 gap-5">
        <Tarjeta className="col-span-12 lg:col-span-4">
          <div className="flex items-center gap-2 border-b border-slate-100 p-3">
            <Selector value={estado} onChange={(e) => setEstado(e.target.value)}>
              <option value="borrador">Por aprobar</option><option value="enviada">Enviadas</option><option value="aceptada">Aceptadas</option>
              <option value="agendada">Agendadas</option><option value="rechazada">Rechazadas</option><option value="escalada">Escaladas</option>
              <option value="">Todas</option>
            </Selector>
            <Boton variante="fantasma" onClick={lista.recargar}><RefreshCw size={16} /></Boton>
          </div>
          <div className="border-b border-slate-100 p-3"><Entrada placeholder="Buscar DT-26-…, empresa o RUC" value={buscar} onChange={(e) => setBuscar(e.target.value)} /></div>
          {lista.datos?.length === 0 && <Vacio texto="No hay cotizaciones en este estado." />}
          <ul className="max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">
            {lista.datos?.filter((c) => !buscar.trim() || [c.numero, c.empresa, c.ruc].some((x) => x?.toLowerCase().includes(buscar.trim().toLowerCase()))).map((c) => (
              <li key={c.numero}>
                <button onClick={() => ir(`/aprobacion/${c.numero}`)}
                  className={cn("w-full px-4 py-3 text-left hover:bg-slate-50", c.numero === numero && "bg-marca-50")}>
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{c.numero}</span>
                    <span className="text-sm font-semibold">{usd(c.totales?.total)}</span>
                  </div>
                  <div className="mt-0.5 flex items-center justify-between text-xs text-slate-500">
                    <span className="truncate">{c.empresa ?? "Sin empresa"}</span>
                    <Insignia tono={c.decision === "BORRADOR_RAPIDO" ? "green" : "amber"}>{c.decision === "BORRADOR_RAPIDO" ? "Rápida" : "Completa"}</Insignia>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </Tarjeta>
        <div className="col-span-12 lg:col-span-8">{numero ? <Detalle numero={numero} alCambiar={lista.recargar} /> : <Tarjeta><Vacio texto="Elige una cotización." /></Tarjeta>}</div>
      </div>
      <NuevaSolicitud abierto={nueva} cerrar={() => setNueva(false)} alCrear={(n) => { lista.recargar(); if (n) ir(`/aprobacion/${n}`); }} />
    </>
  );
}

function Detalle({ numero, alCambiar }: { numero: string; alCambiar: () => void }) {
  const u = sesion.leer()?.usuario;
  const { datos: c, recargar } = useDatos(() => api.get<Cot>(`/cotizaciones/${numero}`), [numero]);
  const [precios, setPrecios] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState("");
  const [pdf, setPdf] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => { setPrecios({}); setFeedback(""); }, [numero]);
  if (!c) return <Tarjeta><Vacio texto="Cargando…" /></Tarjeta>;
  const editable = c.estado === "borrador" && puede(u, "aprobador");
  const cambios = Object.fromEntries(Object.entries(precios).filter(([id, v]) => v !== "" && Number(v) !== Number(c.lineas.find((l) => l.id === id)?.precio_venta)));
  const fallo = c.eventos?.some((e) => e.evento === "envio_fallido") && c.estado === "borrador" && c.eventos?.some((e) => e.evento === "decision_humana" && e.detalle.aprobado);
  const enviar = async (aprobado: boolean) => {
    setOcupado(true);
    try {
      const r = await api.post<{ resultado: string; mensaje: string }>(`/cotizaciones/${numero}/revision`, { aprobado, feedback, precios: cambios });
      avisar(r.mensaje, r.resultado === "error_envio" ? "red" : "green");
      recargar(); alCambiar(); setPrecios({});
    } catch (e) { avisar((e as Error).message, "red"); } finally { setOcupado(false); }
  };
  const reintentar = async () => {
    setOcupado(true);
    try { avisar((await api.post<{ mensaje: string }>(`/cotizaciones/${numero}/reintentar`)).mensaje); recargar(); alCambiar(); }
    catch (e) { avisar((e as Error).message, "red"); } finally { setOcupado(false); }
  };
  return (
    <div className="space-y-5">
      <Tarjeta>
        <TituloTarjeta titulo={`${c.numero} · ${c.empresa ?? "Sin empresa"}`}
          sub={`RUC ${c.ruc ?? "—"} · ${fecha(c.fecha)} · canal ${c.canal}${c.remitente ? ` · ${c.remitente}` : ""}`}
          accion={<div className="flex items-center gap-2"><Insignia tono={ESTADOS[c.estado]?.tono}>{ESTADOS[c.estado]?.texto ?? c.estado}</Insignia>
            <Boton variante="secundario" onClick={async () => setPdf(await api.archivo(`/cotizaciones/${numero}/pdf`))}><FileText size={16} /> PDF</Boton></div>} />
        <div className="space-y-3 p-5">
          <Aviso tono={c.decision === "BORRADOR_RAPIDO" ? "green" : "amber"}><b>{c.decision === "BORRADOR_RAPIDO" ? "Revisión rápida" : "Revisión completa"}:</b> {c.motivo}</Aviso>
          {c.alertas?.map((a) => <Aviso key={a} tono="red">{a}</Aviso>)}
          {c.observaciones && <Aviso tono="amber">{c.observaciones}</Aviso>}
          {c.texto && <details className="rounded-lg bg-slate-50 p-3 text-sm"><summary className="cursor-pointer font-medium text-slate-700">Solicitud original del cliente</summary>
            <p className="mt-2 whitespace-pre-wrap text-slate-600">{c.texto}</p></details>}
        </div>
        <table className="w-full text-sm">
          <thead><tr className="border-y border-slate-200 bg-slate-50 text-left text-xs uppercase text-slate-500">
            <th className="px-5 py-2">Descripción</th><th className="px-3 py-2 text-right">Cant.</th><th className="px-3 py-2 text-right">P. lista</th>
            <th className="px-3 py-2 text-right">P. venta</th><th className="px-5 py-2 text-right">Importe</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {c.lineas.map((l) => {
              const servicio = (l.tipo ?? "servicio") === "servicio";
              const pv = precios[l.id] ?? l.precio_venta;
              return (
                <tr key={l.id} className={servicio ? "" : "bg-slate-50/60 text-slate-600"}>
                  <td className="px-5 py-2.5"><p className="font-medium">{l.nombre}</p>{servicio && <p className="text-xs text-slate-400">{l.id}</p>}</td>
                  <td className="px-3 text-right">{l.cantidad}</td>
                  <td className="px-3 text-right">{servicio ? Number(l.precio_lista).toFixed(2) : ""}</td>
                  <td className="px-3 text-right">{servicio && editable
                    ? <Entrada type="number" step="0.01" className="ml-auto w-28 text-right" value={pv} onChange={(e) => setPrecios({ ...precios, [l.id]: e.target.value })} />
                    : Number(l.precio_venta).toFixed(2)}</td>
                  <td className="px-5 text-right font-medium">{(Number(l.precio_venta) * l.cantidad).toFixed(2)}</td>
                </tr>
              );
            })}
          </tbody>
          <tfoot className="text-sm">
            <tr><td colSpan={4} className="px-5 pt-3 text-right text-slate-500">Subtotal</td><td className="px-5 pt-3 text-right">{usd(c.totales?.subtotal)}</td></tr>
            <tr><td colSpan={4} className="px-5 text-right text-slate-500">IGV 18 %</td><td className="px-5 text-right">{usd(c.totales?.igv)}</td></tr>
            <tr><td colSpan={4} className="px-5 pb-4 text-right font-semibold">Total</td><td className="px-5 pb-4 text-right text-lg font-semibold">{usd(c.totales?.total)}</td></tr>
          </tfoot>
        </table>
        {editable && (
          <div className="space-y-3 border-t border-slate-100 p-5">
            <div><Etiqueta>Comentario (opcional)</Etiqueta><Entrada value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Motivo del ajuste o del rechazo" /></div>
            <div className="flex flex-wrap justify-end gap-2">
              <Boton variante="peligro" cargando={ocupado} onClick={() => enviar(false)} disabled={Object.keys(cambios).length > 0}>Rechazar</Boton>
              {Object.keys(cambios).length > 0
                ? <Boton cargando={ocupado} onClick={() => enviar(false)}>Recalcular con precios nuevos</Boton>
                : <Boton variante="exito" cargando={ocupado} onClick={() => enviar(true)}>Aprobar y enviar{c.remitente ? " por correo" : ""}</Boton>}
            </div>
          </div>
        )}
        {fallo && puede(u, "aprobador") && <div className="border-t border-slate-100 p-5"><Aviso tono="red">El correo no salió. <Boton className="ml-2" cargando={ocupado} onClick={reintentar}>Reintentar envío</Boton></Aviso></div>}
      </Tarjeta>
      <Tarjeta>
        <TituloTarjeta titulo="Historial" sub="Cada paso queda registrado con quién y cuándo" />
        <ol className="space-y-2 p-5 text-sm">
          {c.eventos?.map((e, i) => (
            <li key={i} className="flex gap-3"><span className="w-28 shrink-0 text-xs text-slate-400">{fechaHora(e.fecha)}</span>
              <span><b className="font-medium">{e.evento.replaceAll("_", " ")}</b> · {e.actor}</span></li>
          ))}
        </ol>
      </Tarjeta>
      <Modal abierto={!!pdf} cerrar={() => setPdf(null)} titulo={`Vista previa ${numero}`}>
        {pdf && <iframe src={pdf} className="h-[70vh] w-full rounded border" title="PDF" />}
      </Modal>
    </div>
  );
}

function NuevaSolicitud({ abierto, cerrar, alCrear }: { abierto: boolean; cerrar: () => void; alCrear: (n?: string) => void }) {
  const [texto, setTexto] = useState("Soy de Industrias Demo S.A.C., RUC 20123456789. Necesitamos mantenimiento preventivo de 2 variadores de 45 kW en Trujillo.");
  const [canal, setCanal] = useState("web");
  const [remitente, setRemitente] = useState("");
  const [r, setR] = useState<{ resultado: string; mensaje: string; numero?: string } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const procesar = async () => {
    setOcupado(true);
    try {
      const x = await api.post<{ resultado: string; mensaje: string; numero?: string }>("/solicitudes", { texto, canal, remitente: remitente || null });
      setR(x); alCrear(x.resultado === "pendiente_aprobacion" ? x.numero : undefined);
    } catch (e) { avisar((e as Error).message, "red"); } finally { setOcupado(false); }
  };
  return (
    <Modal abierto={abierto} cerrar={() => { setR(null); cerrar(); }} titulo="Nueva solicitud (registro manual)">
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div><Etiqueta>Canal</Etiqueta><Selector value={canal} onChange={(e) => setCanal(e.target.value)}><option value="web">Web / teléfono</option><option value="whatsapp">WhatsApp</option><option value="correo">Correo</option></Selector></div>
          <div><Etiqueta>Correo del cliente (para enviarle la cotización)</Etiqueta><Entrada value={remitente} onChange={(e) => setRemitente(e.target.value)} placeholder="opcional" /></div>
        </div>
        <div><Etiqueta>Texto de la solicitud</Etiqueta><Area rows={5} value={texto} onChange={(e) => setTexto(e.target.value)} /></div>
        {r && <Aviso tono={r.resultado === "pendiente_aprobacion" ? "green" : "amber"}>{r.mensaje}</Aviso>}
        <div className="flex justify-end"><Boton cargando={ocupado} onClick={procesar}>Procesar</Boton></div>
      </div>
    </Modal>
  );
}

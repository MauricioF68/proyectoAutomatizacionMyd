import { useState } from "react";
import { Encabezado } from "../components/Layout";
import { Area, Aviso, avisar, Boton, Entrada, Etiqueta, Insignia, Selector, Tabla, Tarjeta, TituloTarjeta, useDatos, Vacio } from "../components/ui";
import { api, puede, sesion } from "../lib/api";
import { fecha } from "../lib/utils";

type Tec = { codigo: string; nombre: string; zona: string; especialidades: string[] };
type Cot = { numero: string; empresa: string; oc?: string; ciudad?: string; fecha_propuesta?: string; nota_fecha?: string;
  tecnico_propuesto?: Tec; agenda?: string; tecnico?: Tec; evento_calendario?: { enlace?: string; proveedor?: string } };
type Agenda = { por_confirmar: Cot[]; agendadas: Cot[]; tecnicos: Tec[] };

export default function AgendaPagina() {
  const u = sesion.leer()?.usuario;
  const { datos, recargar } = useDatos(() => api.get<Agenda>("/agenda"));
  const [texto, setTexto] = useState("");
  const registrar = async () => {
    try { const r = await api.post<{ mensaje: string }>("/aceptaciones", { texto }); avisar(r.mensaje, "blue"); setTexto(""); recargar(); }
    catch (e) { avisar((e as Error).message, "red"); }
  };
  if (!datos) return <p className="text-slate-500">Cargando…</p>;
  const semanas = agrupar(datos.agendadas);
  return (
    <>
      <Encabezado titulo="Agenda de visitas" sub="La visita se crea en Google Calendar solo después de tu confirmación" />
      <Tarjeta className="mb-6">
        <TituloTarjeta titulo="Visitas por confirmar" sub="Clientes que aceptaron la cotización" />
        {datos.por_confirmar.length === 0 && <Vacio texto="No hay aceptaciones pendientes." />}
        <div className="divide-y divide-slate-100">
          {datos.por_confirmar.map((c) => <Confirmar key={c.numero} c={c} tecnicos={datos.tecnicos} alListo={recargar} habilitado={puede(u, "aprobador")} />)}
        </div>
      </Tarjeta>
      <div className="grid grid-cols-12 gap-5">
        <Tarjeta className="col-span-12 lg:col-span-8">
          <TituloTarjeta titulo="Visitas agendadas" />
          {datos.agendadas.length === 0 ? <Vacio texto="Aún no hay visitas agendadas." /> : (
            <Tabla cab={["Fecha", "Cotización", "Cliente", "Técnico", "Calendario"]}>
              {semanas.map((c) => (
                <tr key={c.numero}>
                  <td className="px-4 py-2.5 font-medium">{fecha(c.agenda)}</td><td className="px-4">{c.numero}</td><td className="px-4">{c.empresa}</td>
                  <td className="px-4">{c.tecnico?.nombre ?? "—"}</td>
                  <td className="px-4">{c.evento_calendario?.enlace ? <a className="text-marca-500 underline" href={c.evento_calendario.enlace} target="_blank">Abrir</a>
                    : <Insignia>{c.evento_calendario?.proveedor ?? "ics"}</Insignia>}</td>
                </tr>))}
            </Tabla>)}
        </Tarjeta>
        {puede(u, "aprobador") && <Tarjeta className="col-span-12 lg:col-span-4">
          <TituloTarjeta titulo="Registrar aceptación manual" sub="Si el cliente aceptó por teléfono o WhatsApp" />
          <div className="space-y-3 p-5">
            <Area rows={4} value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Aceptamos la DT-26-201, OC-1001. Visita el 10 de diciembre." />
            <Boton className="w-full" onClick={registrar} disabled={texto.length < 5}>Registrar</Boton>
          </div>
        </Tarjeta>}
      </div>
    </>
  );
}

const agrupar = (cs: Cot[]) => [...cs].sort((a, b) => (a.agenda ?? "").localeCompare(b.agenda ?? ""));

function Confirmar({ c, tecnicos, alListo, habilitado }: { c: Cot; tecnicos: Tec[]; alListo: () => void; habilitado: boolean }) {
  const [f, setF] = useState(c.fecha_propuesta ?? "");
  const [tec, setTec] = useState(c.tecnico_propuesto?.codigo ?? "");
  const [ocupado, setOcupado] = useState(false);
  const enviar = async (aprobado: boolean) => {
    setOcupado(true);
    try { const r = await api.post<{ mensaje: string }>(`/cotizaciones/${c.numero}/agenda`, { aprobado, fecha: f, tecnico: tec }); avisar(r.mensaje); alListo(); }
    catch (e) { avisar((e as Error).message, "red"); } finally { setOcupado(false); }
  };
  return (
    <div className="grid grid-cols-12 items-end gap-4 p-5">
      <div className="col-span-12 md:col-span-4"><p className="font-medium">{c.numero} · {c.empresa}</p>
        <p className="text-sm text-slate-500">OC {c.oc ?? "—"}{c.ciudad ? ` · ${c.ciudad}` : ""}</p>
        {c.nota_fecha && <div className="mt-2"><Aviso tono="amber">{c.nota_fecha}</Aviso></div>}</div>
      <div className="col-span-6 md:col-span-3"><Etiqueta>Fecha (lunes a sábado, desde hoy + 2)</Etiqueta><Entrada type="date" value={f} onChange={(e) => setF(e.target.value)} /></div>
      <div className="col-span-6 md:col-span-3"><Etiqueta>Técnico</Etiqueta>
        <Selector value={tec} onChange={(e) => setTec(e.target.value)}>
          {tecnicos.map((t) => <option key={t.codigo} value={t.codigo}>{t.nombre} · {t.zona}</option>)}
        </Selector></div>
      {habilitado && <div className="col-span-12 md:col-span-2 flex gap-2">
        <Boton variante="secundario" cargando={ocupado} onClick={() => enviar(false)}>No</Boton>
        <Boton variante="exito" className="flex-1" cargando={ocupado} onClick={() => enviar(true)}>Confirmar</Boton>
      </div>}
    </div>
  );
}

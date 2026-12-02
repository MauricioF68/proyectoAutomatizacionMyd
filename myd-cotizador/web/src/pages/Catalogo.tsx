import { useMemo, useState } from "react";
import { Encabezado } from "../components/Layout";
import { avisar, Boton, Entrada, Etiqueta, Insignia, Modal, Selector, Tabla, Tarjeta, TituloTarjeta, useDatos } from "../components/ui";
import { api, puede, sesion } from "../lib/api";
import { fechaHora } from "../lib/utils";

type Paquete = { id: string; nombre: string; equipo: string; servicio: string; rango: string | null; precio_lista: number; costo: number; horas: number; incluye: string[] };
type Cat = { paquetes: Paquete[]; rangos: { equipo: string; codigo: string; desde_kw: number; hasta_kw: number }[]; zonas: { ciudad: string; distancia_km: number; traslado_usd: string; cobertura: number }[];
  recargos: { codigo: string; nombre: string; porcentaje: string }[]; descuentos: { codigo: string; nombre: string; porcentaje: string }[]; reglas: Record<string, string> };
type Hist = { tarifa_id: string; anterior: string; nuevo: string; actor: string; motivo: string; fecha: string };

export default function Catalogo() {
  const u = sesion.leer()?.usuario;
  const cat = useDatos(() => api.get<Cat>("/catalogo"));
  const hist = useDatos(() => api.get<Hist[]>("/catalogo/historial"));
  const [equipo, setEquipo] = useState("");
  const [editar, setEditar] = useState<Paquete | null>(null);
  const filas = useMemo(() => (cat.datos?.paquetes ?? []).filter((p) => !equipo || p.equipo === equipo), [cat.datos, equipo]);
  const rango = (p: Paquete) => { const r = cat.datos?.rangos.find((x) => x.equipo === p.equipo && x.codigo === p.rango); return r ? `${r.desde_kw}–${r.hasta_kw} kW` : "Única"; };
  if (!cat.datos) return <p className="text-slate-500">Cargando…</p>;
  const c = cat.datos;
  return (
    <>
      <Encabezado titulo="Catálogo y tarifas" sub="El modelo lee estas tarifas; solo un administrador las cambia y cada cambio queda en el historial">
        <Insignia tono="amber">Precios ilustrativos: reemplazar por los reales de MYD</Insignia>
      </Encabezado>
      <Tarjeta className="mb-6">
        <TituloTarjeta titulo={`Tarifas (${filas.length})`} sub="USD sin IGV" accion={
          <Selector className="w-56" value={equipo} onChange={(e) => setEquipo(e.target.value)}>
            <option value="">Todos los equipos</option>{[...new Set(c.paquetes.map((p) => p.equipo))].map((e) => <option key={e}>{e}</option>)}
          </Selector>} />
        <Tabla cab={["Código", "Servicio", "Potencia", "Precio", "Costo", "Margen", "Horas", ""]}>
          {filas.map((p) => (
            <tr key={p.id} className="hover:bg-slate-50">
              <td className="px-4 py-2 font-mono text-xs">{p.id}</td><td className="px-4">{p.nombre}</td><td className="px-4 text-xs">{rango(p)}</td>
              <td className="px-4 font-medium">{p.precio_lista.toFixed(2)}</td><td className="px-4 text-slate-500">{p.costo.toFixed(2)}</td>
              <td className="px-4">{(100 * (p.precio_lista - p.costo) / p.precio_lista).toFixed(0)} %</td><td className="px-4">{p.horas}</td>
              <td className="px-4 text-right">{puede(u, "administrador") && <Boton variante="fantasma" onClick={() => setEditar(p)}>Editar</Boton>}</td>
            </tr>))}
        </Tabla>
      </Tarjeta>
      <div className="mb-6 grid grid-cols-12 gap-5">
        <Tarjeta className="col-span-12 lg:col-span-5"><TituloTarjeta titulo="Zonas y traslados" />
          <Tabla cab={["Ciudad", "Km", "Traslado", "Cobertura"]}>{c.zonas.map((z) => <tr key={z.ciudad}><td className="px-4 py-2 capitalize">{z.ciudad}</td><td className="px-4">{z.distancia_km}</td>
            <td className="px-4">{Number(z.traslado_usd).toFixed(2)}</td><td className="px-4">{z.cobertura ? <Insignia tono="green">Sí</Insignia> : <Insignia tono="red">Escala</Insignia>}</td></tr>)}</Tabla></Tarjeta>
        <Tarjeta className="col-span-12 lg:col-span-4"><TituloTarjeta titulo="Recargos y descuentos" />
          <ul className="space-y-2 p-5 text-sm">{c.recargos.map((r) => <li key={r.codigo} className="flex justify-between"><span>{r.nombre}</span><b>+{Number(r.porcentaje) * 100} %</b></li>)}
            {c.descuentos.map((d) => <li key={d.codigo} className="flex justify-between"><span>{d.nombre}</span><b>−{Number(d.porcentaje) * 100} %</b></li>)}
            <li className="pt-2 text-xs text-slate-500">Descuento máximo acumulado: {Number(c.reglas.descuento_maximo) * 100} %</li></ul></Tarjeta>
        <Tarjeta className="col-span-12 lg:col-span-3"><TituloTarjeta titulo="Reglas" />
          <ul className="space-y-2 p-5 text-sm">
            <li className="flex justify-between"><span>IGV</span><b>{Number(c.reglas.igv) * 100} %</b></li>
            <li className="flex justify-between"><span>Revisión completa sobre</span><b>USD {c.reglas.umbral_revision_usd}</b></li>
            <li className="flex justify-between"><span>Margen mínimo</span><b>{Number(c.reglas.margen_minimo) * 100} %</b></li>
            <li className="flex justify-between"><span>Validez</span><b>{c.reglas.validez_dias} días</b></li></ul></Tarjeta>
      </div>
      <Tarjeta><TituloTarjeta titulo="Historial de cambios de precio" />
        {hist.datos?.length ? <Tabla cab={["Fecha", "Tarifa", "Antes", "Ahora", "Quién", "Motivo"]}>{hist.datos.map((h, i) => <tr key={i}><td className="px-4 py-2 text-xs">{fechaHora(h.fecha)}</td>
          <td className="px-4 font-mono text-xs">{h.tarifa_id}</td><td className="px-4">{h.anterior}</td><td className="px-4 font-medium">{h.nuevo}</td><td className="px-4">{h.actor}</td><td className="px-4">{h.motivo}</td></tr>)}</Tabla>
          : <p className="px-5 py-6 text-sm text-slate-500">Sin cambios todavía.</p>}</Tarjeta>
      <EditarTarifa p={editar} cerrar={() => setEditar(null)} alGuardar={() => { cat.recargar(); hist.recargar(); }} />
    </>
  );
}

function EditarTarifa({ p, cerrar, alGuardar }: { p: Paquete | null; cerrar: () => void; alGuardar: () => void }) {
  const [precio, setPrecio] = useState("");
  const [motivo, setMotivo] = useState("");
  const guardar = async () => {
    try { await api.put(`/catalogo/tarifas/${p!.id}`, { precio, motivo }); avisar("Tarifa actualizada"); alGuardar(); cerrar(); setPrecio(""); setMotivo(""); }
    catch (e) { avisar((e as Error).message, "red"); }
  };
  return (
    <Modal abierto={!!p} cerrar={cerrar} titulo={`Editar ${p?.id ?? ""}`}>
      <p className="mb-4 text-sm text-slate-600">{p?.nombre} · precio actual USD {p?.precio_lista.toFixed(2)}</p>
      <div className="grid grid-cols-2 gap-3">
        <div><Etiqueta>Precio nuevo (USD sin IGV)</Etiqueta><Entrada type="number" step="0.01" value={precio} onChange={(e) => setPrecio(e.target.value)} /></div>
        <div><Etiqueta>Motivo (obligatorio)</Etiqueta><Entrada value={motivo} onChange={(e) => setMotivo(e.target.value)} /></div>
      </div>
      <div className="mt-4 flex justify-end"><Boton onClick={guardar} disabled={!precio || motivo.length < 5}>Guardar</Boton></div>
    </Modal>
  );
}

// Cliente de la API FastAPI. Todas las llamadas llevan el token de sesión; el tenant lo decide el servidor.

export type Usuario = { usuario: string; nombre: string; rol: "vendedor" | "aprobador" | "admin"; tenant_id: string };

export type Linea = { id: string; nombre: string; cantidad: number; precio_lista: string; precio_venta: string; incluye?: string[] };
export type Totales = { subtotal: string; igv: string; total: string };
export type Cotizacion = {
  numero: string; estado: string; empresa: string | null; ruc: string | null; decision: string | null; motivo: string | null;
  fecha: string; actualizado: string; lineas: Linea[]; totales: Totales; alertas?: string[]; observaciones?: string;
  oc?: string | null; tiene_pdf: boolean; fecha_visita?: string; nota_fecha?: string; eventos?: Evento[];
};
export type Evento = { id: number; numero: string | null; evento: string; actor: string; detalle: Record<string, unknown>; fecha: string };

const CLAVE = "myd.sesion";

export function sesion(): { token: string; usuario: Usuario } | null {
  try {
    const s = sessionStorage.getItem(CLAVE);
    return s ? JSON.parse(s) : null;
  } catch {
    return null;
  }
}

export function guardarSesion(s: { token: string; usuario: Usuario } | null) {
  try {
    if (s) sessionStorage.setItem(CLAVE, JSON.stringify(s));
    else sessionStorage.removeItem(CLAVE);
  } catch {
    /* almacenamiento no disponible: la sesión dura lo que la pestaña */
  }
}

export class ErrorApi extends Error {
  estado: number;
  constructor(estado: number, mensaje: string) {
    super(mensaje);
    this.estado = estado;
  }
}

async function pedir(ruta: string, opciones: RequestInit = {}): Promise<Response> {
  const s = sesion();
  const r = await fetch(`/api${ruta}`, {
    ...opciones,
    headers: { "Content-Type": "application/json", ...(s ? { Authorization: `Bearer ${s.token}` } : {}), ...opciones.headers },
  });
  if (r.status === 401 && s) {
    guardarSesion(null);
    window.location.assign("/login");
  }
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const d = await r.json();
      msg = typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail);
    } catch {
      /* respuesta sin JSON */
    }
    throw new ErrorApi(r.status, msg);
  }
  return r;
}

export const api = {
  get: async <T,>(ruta: string) => (await pedir(ruta)).json() as Promise<T>,
  post: async <T,>(ruta: string, cuerpo: unknown) => (await pedir(ruta, { method: "POST", body: JSON.stringify(cuerpo) })).json() as Promise<T>,
  /** Descarga un archivo protegido (PDF, CSV) y lo abre o guarda en el navegador. */
  descargar: async (ruta: string, nombre: string, abrir = false) => {
    const blob = await (await pedir(ruta)).blob();
    const url = URL.createObjectURL(blob);
    if (abrir) window.open(url, "_blank");
    else {
      const a = document.createElement("a");
      a.href = url;
      a.download = nombre;
      a.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  },
};

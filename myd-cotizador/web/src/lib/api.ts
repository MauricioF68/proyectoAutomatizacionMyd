// Cliente de la API. El token de sesión vive en sessionStorage (se borra al cerrar la pestaña).
export type Usuario = { usuario: string; nombre: string; rol: "vendedor" | "aprobador" | "administrador"; tenant_id: string };

const CLAVE = "myd.sesion";

export const sesion = {
  leer(): { token: string; usuario: Usuario } | null {
    const s = sessionStorage.getItem(CLAVE);
    return s ? JSON.parse(s) : null;
  },
  guardar(token: string, usuario: Usuario) {
    sessionStorage.setItem(CLAVE, JSON.stringify({ token, usuario }));
  },
  cerrar() {
    sessionStorage.removeItem(CLAVE);
    location.href = "/";
  },
};

export class ErrorApi extends Error {
  constructor(public estado: number, mensaje: string) {
    super(mensaje);
  }
}

async function pedir<T>(metodo: string, ruta: string, cuerpo?: unknown): Promise<T> {
  const s = sesion.leer();
  const r = await fetch(`/api${ruta}`, {
    method: metodo,
    headers: { "Content-Type": "application/json", ...(s ? { Authorization: `Bearer ${s.token}` } : {}) },
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });
  if (r.status === 401 && s) sesion.cerrar();
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch { /* sin cuerpo */ }
    throw new ErrorApi(r.status, msg);
  }
  return r.json() as Promise<T>;
}

export const api = {
  get: <T,>(r: string) => pedir<T>("GET", r),
  post: <T,>(r: string, c?: unknown) => pedir<T>("POST", r, c ?? {}),
  put: <T,>(r: string, c?: unknown) => pedir<T>("PUT", r, c ?? {}),
  async archivo(ruta: string): Promise<string> {
    const s = sesion.leer();
    const r = await fetch(`/api${ruta}`, { headers: s ? { Authorization: `Bearer ${s.token}` } : {} });
    if (!r.ok) throw new ErrorApi(r.status, r.statusText);
    return URL.createObjectURL(await r.blob());
  },
};

export const puede = (u: Usuario | undefined, rol: Usuario["rol"]) =>
  !!u && { vendedor: 1, aprobador: 2, administrador: 3 }[u.rol] >= { vendedor: 1, aprobador: 2, administrador: 3 }[rol];

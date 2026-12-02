// Componentes base al estilo shadcn/ui: Tailwind puro, sin dependencias extra.
import { useEffect, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { cn } from "../lib/utils";

type Variante = "primario" | "secundario" | "peligro" | "fantasma" | "exito";
const VAR: Record<Variante, string> = {
  primario: "bg-marca-600 text-white hover:bg-marca-700",
  secundario: "bg-white text-slate-700 border border-slate-300 hover:bg-slate-50",
  peligro: "bg-white text-red-700 border border-red-300 hover:bg-red-50",
  exito: "bg-emerald-600 text-white hover:bg-emerald-700",
  fantasma: "text-slate-600 hover:bg-slate-100",
};

export function Boton({ variante = "primario", className, cargando, children, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; cargando?: boolean }) {
  return (
    <button {...p} disabled={p.disabled || cargando}
      className={cn("inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:opacity-50 disabled:cursor-not-allowed", VAR[variante], className)}>
      {cargando && <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

export const Tarjeta = ({ className, children }: { className?: string; children: ReactNode }) => (
  <div className={cn("rounded-xl border border-slate-200 bg-white shadow-sm", className)}>{children}</div>
);

export const TituloTarjeta = ({ titulo, sub, accion }: { titulo: string; sub?: string; accion?: ReactNode }) => (
  <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
    <div>
      <h3 className="font-semibold text-slate-900">{titulo}</h3>
      {sub && <p className="mt-0.5 text-sm text-slate-500">{sub}</p>}
    </div>
    {accion}
  </div>
);

const TONOS: Record<string, string> = {
  amber: "bg-amber-50 text-amber-800 ring-amber-200", blue: "bg-blue-50 text-blue-800 ring-blue-200",
  green: "bg-emerald-50 text-emerald-800 ring-emerald-200", red: "bg-red-50 text-red-800 ring-red-200",
  violet: "bg-violet-50 text-violet-800 ring-violet-200", slate: "bg-slate-100 text-slate-700 ring-slate-200",
};
export const Insignia = ({ tono = "slate", children }: { tono?: string; children: ReactNode }) => (
  <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", TONOS[tono] ?? TONOS.slate)}>{children}</span>
);

const base = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-marca-500 focus:outline-none focus:ring-2 focus:ring-marca-100";
export const Entrada = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={cn(base, p.className)} />;
export const Area = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea {...p} className={cn(base, p.className)} />;
export const Selector = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={cn(base, p.className)} />;
export const Etiqueta = ({ children }: { children: ReactNode }) => <label className="mb-1 block text-xs font-medium text-slate-600">{children}</label>;

export const Indicador = ({ titulo, valor, detalle, tono }: { titulo: string; valor: ReactNode; detalle?: string; tono?: string }) => (
  <Tarjeta className="p-4">
    <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{titulo}</p>
    <p className={cn("mt-1 text-2xl font-semibold text-slate-900", tono)}>{valor}</p>
    {detalle && <p className="mt-0.5 text-xs text-slate-500">{detalle}</p>}
  </Tarjeta>
);

export const Vacio = ({ texto }: { texto: string }) => <p className="px-5 py-10 text-center text-sm text-slate-500">{texto}</p>;

export function Tabla({ cab, children }: { cab: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr className="border-b border-slate-200 bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
          {cab.map((c) => <th key={c} className="px-4 py-2.5 font-medium">{c}</th>)}
        </tr></thead>
        <tbody className="divide-y divide-slate-100">{children}</tbody>
      </table>
    </div>
  );
}

export const Aviso = ({ tono = "blue", children }: { tono?: "blue" | "amber" | "red" | "green"; children: ReactNode }) => (
  <div className={cn("rounded-lg px-4 py-3 text-sm ring-1 ring-inset", TONOS[tono])}>{children}</div>
);

// Mensajes breves de resultado (arriba a la derecha).
let empujar: (m: { texto: string; tono: string }) => void = () => {};
export const avisar = (texto: string, tono: "green" | "red" | "blue" = "green") => empujar({ texto, tono });
export function Avisos() {
  const [lista, setLista] = useState<{ id: number; texto: string; tono: string }[]>([]);
  useEffect(() => {
    empujar = (m) => {
      const id = Date.now() + Math.random();
      setLista((l) => [...l, { id, ...m }]);
      setTimeout(() => setLista((l) => l.filter((x) => x.id !== id)), 5000);
    };
  }, []);
  return (
    <div className="fixed right-4 top-4 z-50 flex w-96 flex-col gap-2">
      {lista.map((m) => <div key={m.id} className={cn("rounded-lg px-4 py-3 text-sm shadow-lg ring-1", TONOS[m.tono])}>{m.texto}</div>)}
    </div>
  );
}

export function Modal({ abierto, cerrar, titulo, children }: { abierto: boolean; cerrar: () => void; titulo: string; children: ReactNode }) {
  if (!abierto) return null;
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-4" onClick={cerrar}>
      <div className="w-full max-w-2xl rounded-xl bg-white shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h3 className="font-semibold">{titulo}</h3>
          <button onClick={cerrar} className="text-slate-400 hover:text-slate-600">✕</button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function useDatos<T>(cargar: () => Promise<T>, deps: unknown[] = []) {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    let vivo = true;
    cargar().then((d) => vivo && (setDatos(d), setError(null))).catch((e) => vivo && setError(e.message));
    return () => { vivo = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, n]);
  return { datos, error, recargar: () => setN((x) => x + 1) };
}

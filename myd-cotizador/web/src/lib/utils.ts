import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...c: ClassValue[]) => twMerge(clsx(c));

export const usd = (v: string | number | null | undefined) =>
  v === null || v === undefined || v === "" ? "—" : `USD ${Number(v).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const fecha = (v?: string | null) => (v ? new Date(v.length <= 10 ? v + "T12:00:00" : v).toLocaleDateString("es-PE", { day: "2-digit", month: "short", year: "numeric" }) : "—");

export const fechaHora = (v?: string | null) => (v ? new Date(v).toLocaleString("es-PE", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

export const ESTADOS: Record<string, { texto: string; tono: string }> = {
  borrador: { texto: "Por aprobar", tono: "amber" },
  enviada: { texto: "Enviada", tono: "blue" },
  aceptada: { texto: "Aceptada", tono: "violet" },
  agendada: { texto: "Agendada", tono: "green" },
  rechazada: { texto: "Rechazada", tono: "slate" },
  escalada: { texto: "Escalada", tono: "red" },
  vencida: { texto: "Vencida", tono: "slate" },
};

export const TIPOS_CORREO: Record<string, { texto: string; tono: string }> = {
  solicitud: { texto: "Solicitud", tono: "blue" },
  aceptacion: { texto: "Aceptación", tono: "green" },
  dudoso: { texto: "Dudoso", tono: "amber" },
  no_relacionado: { texto: "No relacionado", tono: "slate" },
};

// Presentación únicamente: los montos llegan ya calculados por el backend (invariante 2) y aquí solo se formatean.
import { Badge } from "@mantine/core";

export const ESTADOS: Record<string, { etiqueta: string; color: string }> = {
  borrador: { etiqueta: "Pendiente", color: "yellow" },
  enviada: { etiqueta: "Aprobada / enviada", color: "blue" },
  aceptada: { etiqueta: "Aceptada", color: "grape" },
  agendada: { etiqueta: "Agendada", color: "teal" },
  rechazada: { etiqueta: "Rechazada", color: "gray" },
  escalada: { etiqueta: "Escalada", color: "red" },
};

export function EstadoBadge({ estado }: { estado: string }) {
  const e = ESTADOS[estado] ?? { etiqueta: estado, color: "gray" };
  return (
    <Badge color={e.color} variant="light">
      {e.etiqueta}
    </Badge>
  );
}

const usd = new Intl.NumberFormat("es-PE", { style: "currency", currency: "USD", minimumFractionDigits: 2 });
export const dinero = (x: string | number | undefined | null) => usd.format(Number(x ?? 0));

export const fechaHora = (iso: string) => new Date(iso).toLocaleString("es-PE", { dateStyle: "medium", timeStyle: "short" });
export const fecha = (iso: string) => new Date(iso.length === 10 ? iso + "T12:00:00" : iso).toLocaleDateString("es-PE", { dateStyle: "medium" });

export const RESULTADOS: Record<string, { titulo: string; color: string }> = {
  pendiente_aprobacion: { titulo: "Borrador listo para aprobación", color: "green" },
  datos_incompletos: { titulo: "Faltan datos del cliente", color: "yellow" },
  escalada: { titulo: "Escalada al administrador", color: "red" },
  duplicado: { titulo: "Solicitud duplicada", color: "blue" },
  enviada: { titulo: "Cotización aprobada y PDF generado", color: "green" },
  rechazada: { titulo: "Cotización rechazada", color: "gray" },
  pendiente_confirmacion: { titulo: "Aceptación registrada: falta confirmar la visita", color: "green" },
  agendada: { titulo: "Visita agendada", color: "teal" },
};

export const EVENTOS: Record<string, string> = {
  solicitud_recibida: "Solicitud recibida",
  cotizacion_borrador: "Borrador generado",
  decision_humana: "Decisión humana",
  precios_ajustados: "Precios ajustados",
  estado_enviada: "Aprobada y enviada",
  estado_rechazada: "Rechazada",
  estado_escalada: "Escalada",
  estado_aceptada: "Aceptada por el cliente",
  estado_agendada: "Visita agendada",
  agenda_rechazada: "Agenda no confirmada",
  escalada: "Escalada (sin número)",
  datos_incompletos: "Datos incompletos",
  inicio_sesion: "Inicio de sesión",
  usuario_creado: "Usuario creado",
};

import { Alert, Badge, Button, Card, Group, SimpleGrid, Stack, Text, Textarea, Title } from "@mantine/core";
import { DateInput } from "@mantine/dates";
import { IconCalendarCheck } from "@tabler/icons-react";
import dayjs from "dayjs";
import { useState } from "react";

import { api, Cotizacion, Usuario } from "../api";
import { dinero, fecha, RESULTADOS } from "../formato";
import { puede } from "../roles";
import { accion, usarDatos } from "../usarDatos";

type Respuesta = { resultado: string; mensaje: string };

// Misma regla que graph.fecha_valida (lunes a sábado, desde hoy + 2); el servidor la vuelve a aplicar.
const minima = dayjs().add(2, "day").startOf("day").toDate();
const esDomingo = (d: Date) => d.getDay() === 0;

function PorConfirmar({ c, usuario, alTerminar }: { c: Cotizacion; usuario: Usuario; alTerminar: () => void }) {
  const [dia, setDia] = useState<Date | null>(c.fecha_visita ? dayjs(c.fecha_visita).toDate() : null);
  const [ocupado, setOcupado] = useState(false);
  const confirmar = async (aprobado: boolean) => {
    setOcupado(true);
    const r = await accion(() => api.post<Respuesta>(`/cotizaciones/${c.numero}/agenda`,
      { aprobado, fecha: aprobado && dia ? dayjs(dia).format("YYYY-MM-DD") : null }), (x) => x.mensaje);
    setOcupado(false);
    if (r) alTerminar();
  };
  return (
    <Card withBorder>
      <Stack gap="xs">
        <Group justify="space-between">
          <Text fw={700}>{c.numero} · {c.empresa}</Text>
          <Badge variant="light" color="grape">OC: {c.oc || "sin OC"}</Badge>
        </Group>
        <Text size="sm" c="dimmed">Total {dinero(c.totales.total)}</Text>
        {c.nota_fecha && <Alert color="yellow" p="xs">{c.nota_fecha}</Alert>}
        <DateInput label="Fecha de visita" value={dia} onChange={setDia} minDate={minima} excludeDate={esDomingo}
          valueFormat="DD/MM/YYYY" disabled={!puede(usuario, "aprobador")} />
        {puede(usuario, "aprobador") && (
          <Group justify="flex-end">
            <Button variant="default" loading={ocupado} onClick={() => confirmar(false)}>No confirmar</Button>
            <Button leftSection={<IconCalendarCheck size={16} />} loading={ocupado} disabled={!dia} onClick={() => confirmar(true)}>
              Confirmar programación</Button>
          </Group>
        )}
      </Stack>
    </Card>
  );
}

export default function Agenda({ usuario }: { usuario: Usuario }) {
  const { datos, recargar } = usarDatos<Cotizacion[]>("/agenda");
  const [texto, setTexto] = useState("");
  const [ultimo, setUltimo] = useState<Respuesta | null>(null);
  const porConfirmar = (datos ?? []).filter((c) => c.estado === "aceptada");
  const agendadas = (datos ?? []).filter((c) => c.estado === "agendada").sort((a, b) => (a.fecha_visita ?? "").localeCompare(b.fecha_visita ?? ""));

  const registrar = async () => {
    const r = await accion(() => api.post<Respuesta>("/aceptaciones", { texto }));
    setUltimo(r);
    if (r) { setTexto(""); recargar(); }
  };

  return (
    <Stack>
      <Title order={2}>Aceptación y agenda</Title>
      <Card withBorder>
        <Stack>
          <Textarea label="Respuesta del cliente" autosize minRows={3} value={texto} onChange={(e) => setTexto(e.currentTarget.value)}
            placeholder="Aceptamos la cotización DT-26-198. Adjuntamos OC-0001. Fecha sugerida: 2026-12-10." />
          <Group justify="flex-end"><Button onClick={registrar} disabled={texto.trim().length < 5}>Registrar aceptación</Button></Group>
          {ultimo && <Alert color={RESULTADOS[ultimo.resultado]?.color ?? "yellow"}>{ultimo.mensaje}</Alert>}
        </Stack>
      </Card>

      <Title order={4}>Por confirmar ({porConfirmar.length})</Title>
      {porConfirmar.length === 0 && <Text c="dimmed">No hay aceptaciones pendientes de programar.</Text>}
      <SimpleGrid cols={{ base: 1, md: 2 }}>
        {porConfirmar.map((c) => <PorConfirmar key={c.numero} c={c} usuario={usuario} alTerminar={recargar} />)}
      </SimpleGrid>

      <Title order={4}>Visitas agendadas ({agendadas.length})</Title>
      {agendadas.length === 0 && <Text c="dimmed">Aún no hay visitas agendadas.</Text>}
      <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
        {agendadas.map((c) => (
          <Card key={c.numero} withBorder>
            <Text size="xs" c="dimmed" tt="uppercase">{c.fecha_visita ? fecha(c.fecha_visita) : "—"}</Text>
            <Text fw={700}>{c.numero}</Text>
            <Text size="sm">{c.empresa}</Text>
          </Card>
        ))}
      </SimpleGrid>
    </Stack>
  );
}

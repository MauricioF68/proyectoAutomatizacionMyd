import { Alert, Badge, Button, Card, Group, NumberInput, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { IconCheck, IconPencil, IconX } from "@tabler/icons-react";
import { useState } from "react";

import { api, Cotizacion, Usuario } from "../api";
import { dinero, fecha } from "../formato";
import { puede } from "../roles";
import { accion, usarDatos } from "../usarDatos";

type Respuesta = { mensaje: string };

function TarjetaPendiente({ c, usuario, alTerminar }: { c: Cotizacion; usuario: Usuario; alTerminar: () => void }) {
  const [precios, setPrecios] = useState<Record<string, number>>({});
  const [feedback, setFeedback] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const aprobador = puede(usuario, "aprobador");

  // Solo los precios que realmente cambiaron se envían; el recálculo lo hace pricing.py en el servidor.
  const cambios = Object.fromEntries(
    Object.entries(precios).filter(([id, v]) => Math.abs(v - Number(c.lineas.find((l) => l.id === id)?.precio_venta)) > 0.001)
      .map(([id, v]) => [id, v.toFixed(2)]),
  );
  const hayCambios = Object.keys(cambios).length > 0;

  const revisar = async (cuerpo: object) => {
    setOcupado(true);
    const r = await accion(() => api.post<Respuesta>(`/cotizaciones/${c.numero}/revision`, { feedback, ...cuerpo }), (x) => x.mensaje);
    setOcupado(false);
    if (r) alTerminar();
  };

  const completa = c.decision === "BORRADOR_REVISION";
  return (
    <Card withBorder>
      <Stack gap="sm">
        <Group justify="space-between" align="flex-start">
          <div>
            <Group gap="xs">
              <Title order={3}>{c.numero}</Title>
              <Badge color={completa ? "orange" : "green"} variant="light">{completa ? "Revisión completa" : "Revisión rápida"}</Badge>
            </Group>
            <Text fw={600}>{c.empresa}</Text>
            <Text size="sm" c="dimmed">RUC {c.ruc} · {fecha(c.fecha)}</Text>
          </div>
          <div style={{ textAlign: "right" }}>
            <Text size="xs" c="dimmed" tt="uppercase">Total con IGV</Text>
            <Text fz={26} fw={700}>{dinero(c.totales.total)}</Text>
          </div>
        </Group>
        <Text size="sm"><b>Motivo:</b> {c.motivo}</Text>
        {c.observaciones && <Alert color="yellow" title="Observaciones del extractor">{c.observaciones}</Alert>}
        {c.alertas?.map((a) => <Alert key={a} color="orange">{a}</Alert>)}

        <Table.ScrollContainer minWidth={560}>
          <Table>
            <Table.Thead>
              <Table.Tr><Table.Th>Paquete</Table.Th><Table.Th ta="right">Cant.</Table.Th><Table.Th ta="right">Precio lista</Table.Th>
                <Table.Th w={170}>Precio venta (USD)</Table.Th></Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {c.lineas.map((l) => (
                <Table.Tr key={l.id}>
                  <Table.Td>{l.nombre}</Table.Td>
                  <Table.Td ta="right">{l.cantidad}</Table.Td>
                  <Table.Td ta="right">{dinero(l.precio_lista)}</Table.Td>
                  <Table.Td>
                    <NumberInput size="xs" min={0} decimalScale={2} fixedDecimalScale disabled={!aprobador}
                      value={precios[l.id] ?? Number(l.precio_venta)} onChange={(v) => setPrecios({ ...precios, [l.id]: Number(v) })} />
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {hayCambios && (
          <Alert color="orange">Cambiaste precios: aplica el ajuste para recalcular y volver a revisar antes de aprobar
            (precio distinto al de lista → revisión completa, invariante 5).</Alert>
        )}

        {aprobador ? (
          <>
            <TextInput placeholder="Comentario (opcional; obligatorio al rechazar es buena práctica)" value={feedback}
              onChange={(e) => setFeedback(e.currentTarget.value)} />
            <Group justify="flex-end">
              <Button variant="default" color="red" leftSection={<IconX size={16} />} loading={ocupado}
                onClick={() => revisar({ aprobado: false })}>Rechazar</Button>
              <Button variant="light" leftSection={<IconPencil size={16} />} disabled={!hayCambios} loading={ocupado}
                onClick={() => revisar({ aprobado: false, precios: cambios })}>Aplicar ajuste de precios</Button>
              <Button leftSection={<IconCheck size={16} />} disabled={hayCambios} loading={ocupado}
                onClick={() => revisar({ aprobado: true })}>Aprobar y generar PDF</Button>
            </Group>
          </>
        ) : (
          <Text size="sm" c="dimmed">Solo un usuario con rol aprobador puede aprobar, ajustar o rechazar.</Text>
        )}
      </Stack>
    </Card>
  );
}

export default function Bandeja({ usuario }: { usuario: Usuario }) {
  const { datos, recargar, cargando } = usarDatos<Cotizacion[]>("/pendientes");
  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Bandeja de aprobación</Title>
        <Badge size="lg" variant="light">{datos?.length ?? 0} pendientes</Badge>
      </Group>
      <Text c="dimmed" size="sm">Ninguna cotización sale sin aprobación humana (invariante 3). Aprobar genera el PDF con la plantilla única.</Text>
      {!cargando && datos?.length === 0 && <Alert color="green">No hay borradores pendientes de aprobación.</Alert>}
      {datos?.map((c) => <TarjetaPendiente key={c.numero + c.actualizado} c={c} usuario={usuario} alTerminar={recargar} />)}
    </Stack>
  );
}

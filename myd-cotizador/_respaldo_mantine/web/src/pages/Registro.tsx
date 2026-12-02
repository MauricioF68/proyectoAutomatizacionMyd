import { Button, Card, Drawer, Group, Select, Stack, Table, Tabs, Text, TextInput, Timeline, Title } from "@mantine/core";
import { IconFileTypePdf, IconSearch } from "@tabler/icons-react";
import { useState } from "react";

import { api, Cotizacion, Evento } from "../api";
import { dinero, ESTADOS, EstadoBadge, EVENTOS, fecha, fechaHora } from "../formato";
import { accion, usarDatos } from "../usarDatos";

function Detalle({ numero }: { numero: string }) {
  const { datos: c } = usarDatos<Cotizacion>(`/cotizaciones/${numero}`);
  if (!c) return null;
  return (
    <Stack>
      <Group justify="space-between">
        <EstadoBadge estado={c.estado} />
        {c.tiene_pdf && (
          <Button size="xs" variant="light" leftSection={<IconFileTypePdf size={16} />}
            onClick={() => accion(() => api.descargar(`/cotizaciones/${numero}/pdf`, `${numero}.pdf`, true))}>Ver PDF</Button>
        )}
      </Group>
      <div>
        <Text fw={600}>{c.empresa}</Text>
        <Text size="sm" c="dimmed">RUC {c.ruc} · {c.decision} · {c.motivo}</Text>
      </div>
      <Table fz="sm">
        <Table.Tbody>
          {c.lineas.map((l) => (
            <Table.Tr key={l.id}><Table.Td>{l.nombre}</Table.Td><Table.Td>x{l.cantidad}</Table.Td>
              <Table.Td ta="right">{dinero(l.precio_venta)}</Table.Td></Table.Tr>
          ))}
          <Table.Tr><Table.Td colSpan={2} fw={700}>Total con IGV</Table.Td><Table.Td ta="right" fw={700}>{dinero(c.totales.total)}</Table.Td></Table.Tr>
        </Table.Tbody>
      </Table>
      <Title order={5}>Historial</Title>
      <Timeline bulletSize={14} lineWidth={2} active={c.eventos?.length}>
        {[...(c.eventos ?? [])].reverse().map((e) => (
          <Timeline.Item key={e.id} title={EVENTOS[e.evento] ?? e.evento}>
            <Text size="xs" c="dimmed">{fechaHora(e.fecha)} · {e.actor}</Text>
          </Timeline.Item>
        ))}
      </Timeline>
    </Stack>
  );
}

export default function Registro() {
  const { datos } = usarDatos<Cotizacion[]>("/cotizaciones");
  const { datos: eventos } = usarDatos<Evento[]>("/eventos?limite=300");
  const [estado, setEstado] = useState<string | null>(null);
  const [busca, setBusca] = useState("");
  const [abierta, setAbierta] = useState<string | null>(null);

  const filtradas = (datos ?? []).filter((c) => (!estado || c.estado === estado) &&
    (!busca || `${c.numero} ${c.empresa} ${c.ruc}`.toLowerCase().includes(busca.toLowerCase())));

  return (
    <Stack>
      <Title order={2}>Registro y trazabilidad</Title>
      <Tabs defaultValue="cotizaciones">
        <Tabs.List>
          <Tabs.Tab value="cotizaciones">Cotizaciones</Tabs.Tab>
          <Tabs.Tab value="bitacora">Bitácora de eventos</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="cotizaciones" pt="md">
          <Card withBorder>
            <Group mb="sm">
              <TextInput leftSection={<IconSearch size={16} />} placeholder="Número, cliente o RUC" value={busca}
                onChange={(e) => setBusca(e.currentTarget.value)} style={{ flex: 1, minWidth: 200 }} />
              <Select placeholder="Todos los estados" clearable value={estado} onChange={setEstado} w={220}
                data={Object.entries(ESTADOS).map(([v, e]) => ({ value: v, label: e.etiqueta }))} />
            </Group>
            <Table.ScrollContainer minWidth={640}>
              <Table highlightOnHover>
                <Table.Thead>
                  <Table.Tr><Table.Th>Número</Table.Th><Table.Th>Cliente</Table.Th><Table.Th>Estado</Table.Th>
                    <Table.Th>Decisión</Table.Th><Table.Th ta="right">Total</Table.Th><Table.Th>Fecha</Table.Th></Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {filtradas.map((c) => (
                    <Table.Tr key={c.numero} style={{ cursor: "pointer" }} onClick={() => setAbierta(c.numero)}>
                      <Table.Td fw={600}>{c.numero}</Table.Td><Table.Td>{c.empresa}</Table.Td>
                      <Table.Td><EstadoBadge estado={c.estado} /></Table.Td><Table.Td>{c.decision}</Table.Td>
                      <Table.Td ta="right">{dinero(c.totales?.total)}</Table.Td><Table.Td>{fecha(c.fecha)}</Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            </Table.ScrollContainer>
            {filtradas.length === 0 && <Text c="dimmed" ta="center" py="md">Sin resultados.</Text>}
          </Card>
        </Tabs.Panel>
        <Tabs.Panel value="bitacora" pt="md">
          <Card withBorder>
            <Table.ScrollContainer minWidth={640}>
              <Table fz="sm" striped>
                <Table.Thead>
                  <Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Cotización</Table.Th><Table.Th>Evento</Table.Th>
                    <Table.Th>Actor</Table.Th><Table.Th>Detalle</Table.Th></Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {eventos?.map((e) => (
                    <Table.Tr key={e.id}>
                      <Table.Td style={{ whiteSpace: "nowrap" }}>{fechaHora(e.fecha)}</Table.Td><Table.Td>{e.numero ?? "—"}</Table.Td>
                      <Table.Td>{EVENTOS[e.evento] ?? e.evento}</Table.Td><Table.Td>{e.actor}</Table.Td>
                      <Table.Td><Text size="xs" c="dimmed" lineClamp={2}>{JSON.stringify(e.detalle)}</Text></Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            </Table.ScrollContainer>
          </Card>
        </Tabs.Panel>
      </Tabs>
      <Drawer opened={!!abierta} onClose={() => setAbierta(null)} title={<Title order={4}>{abierta}</Title>} position="right" size="md">
        {abierta && <Detalle numero={abierta} />}
      </Drawer>
    </Stack>
  );
}

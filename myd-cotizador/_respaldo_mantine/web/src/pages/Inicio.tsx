import { Button, Card, Group, SimpleGrid, Stack, Table, Text, Title } from "@mantine/core";
import { IconInbox, IconPlus } from "@tabler/icons-react";
import { useNavigate } from "react-router-dom";

import { Cotizacion, Usuario } from "../api";
import { dinero, EstadoBadge, fecha } from "../formato";
import { usarDatos } from "../usarDatos";

export function Kpi({ titulo, valor, color, ayuda }: { titulo: string; valor: string | number; color?: string; ayuda?: string }) {
  return (
    <Card withBorder padding="md">
      <Text size="xs" c="dimmed" tt="uppercase" fw={600}>{titulo}</Text>
      <Text fz={28} fw={700} c={color}>{valor}</Text>
      {ayuda && <Text size="xs" c="dimmed">{ayuda}</Text>}
    </Card>
  );
}

export default function Inicio({ usuario }: { usuario: Usuario }) {
  const { datos } = usarDatos<Cotizacion[]>("/cotizaciones");
  const navegar = useNavigate();
  const todas = datos ?? [];
  const n = (e: string) => todas.filter((c) => c.estado === e).length;

  return (
    <Stack>
      <Group justify="space-between">
        <div>
          <Title order={2}>Hola, {usuario.nombre}</Title>
          <Text c="dimmed">Resumen de cotizaciones de {usuario.tenant_id}</Text>
        </div>
        <Group>
          <Button leftSection={<IconPlus size={16} />} onClick={() => navegar("/nueva")}>Nueva solicitud</Button>
          <Button variant="light" leftSection={<IconInbox size={16} />} onClick={() => navegar("/bandeja")}>Ir a la bandeja</Button>
        </Group>
      </Group>
      <SimpleGrid cols={{ base: 2, sm: 3, lg: 5 }}>
        <Kpi titulo="Pendientes de aprobación" valor={n("borrador")} color="yellow.7" />
        <Kpi titulo="Enviadas" valor={n("enviada")} color="blue.7" />
        <Kpi titulo="Por agendar" valor={n("aceptada")} color="grape.7" />
        <Kpi titulo="Agendadas" valor={n("agendada")} color="teal.7" />
        <Kpi titulo="Escaladas" valor={n("escalada")} color="red.7" />
      </SimpleGrid>
      <Card withBorder>
        <Title order={4} mb="sm">Últimas cotizaciones</Title>
        {todas.length === 0 ? (
          <Text c="dimmed">Aún no hay cotizaciones. Registra la primera desde “Nueva solicitud”.</Text>
        ) : (
          <Table.ScrollContainer minWidth={560}>
            <Table highlightOnHover>
              <Table.Thead>
                <Table.Tr><Table.Th>Número</Table.Th><Table.Th>Cliente</Table.Th><Table.Th>Estado</Table.Th>
                  <Table.Th ta="right">Total</Table.Th><Table.Th>Fecha</Table.Th></Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {todas.slice(0, 8).map((c) => (
                  <Table.Tr key={c.numero}>
                    <Table.Td fw={600}>{c.numero}</Table.Td><Table.Td>{c.empresa}</Table.Td>
                    <Table.Td><EstadoBadge estado={c.estado} /></Table.Td>
                    <Table.Td ta="right">{dinero(c.totales?.total)}</Table.Td><Table.Td>{fecha(c.fecha)}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        )}
      </Card>
    </Stack>
  );
}

import { BarChart } from "@mantine/charts";
import { Alert, Button, Card, Group, SimpleGrid, Stack, Table, Text, Title } from "@mantine/core";
import { DatePickerInput } from "@mantine/dates";
import { IconDownload } from "@tabler/icons-react";
import dayjs from "dayjs";
import { useState } from "react";

import { api } from "../api";
import { dinero, ESTADOS } from "../formato";
import { accion, usarDatos } from "../usarDatos";
import { Kpi } from "./Inicio";

// Todo lo que se muestra aquí ya viene calculado por src/myd/reportes.py (Decimal, invariante 2).
type Resumen = {
  kpis: {
    recibidas: number; cotizadas: number; aprobadas: number; rechazadas: number; pendientes: number; escaladas: number;
    datos_incompletos: number; duplicadas: number; tasa_aprobacion: number | null;
    monto_cotizado: string; monto_aprobado: string; ticket_promedio: string;
  };
  embudo: { etapa: string; cantidad: number }[];
  estados: Record<string, number>;
  canales: Record<string, number>;
  tipo_revision: Record<string, number>;
  por_mes: { mes: string; recibidas: number; cotizadas: number; aprobadas: number; rechazadas: number; monto_aprobado: string }[];
  top_clientes: { empresa: string; cotizaciones: number; aprobadas: number; monto_aprobado: string }[];
  top_paquetes: { id: string; nombre: string; unidades: number; veces: number }[];
};

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const nombreMes = (m: string) => `${MESES[Number(m.slice(5, 7)) - 1]} ${m.slice(2, 4)}`;

function Grafico({ titulo, children, sub }: { titulo: string; sub?: string; children: React.ReactNode }) {
  return (
    <Card withBorder>
      <Text fw={600}>{titulo}</Text>
      {sub && <Text size="xs" c="dimmed" mb="sm">{sub}</Text>}
      {children}
    </Card>
  );
}

function TablaDistribucion({ datos, etiqueta }: { datos: Record<string, number>; etiqueta: (k: string) => string }) {
  const total = Object.values(datos).reduce((a, b) => a + b, 0);
  return (
    <Table fz="sm">
      <Table.Tbody>
        {Object.entries(datos).sort((a, b) => b[1] - a[1]).map(([k, v]) => (
          <Table.Tr key={k}>
            <Table.Td>{etiqueta(k)}</Table.Td><Table.Td ta="right" fw={600}>{v}</Table.Td>
            <Table.Td ta="right" c="dimmed" w={70}>{total ? Math.round((100 * v) / total) : 0} %</Table.Td>
          </Table.Tr>
        ))}
      </Table.Tbody>
    </Table>
  );
}

export default function Reportes() {
  const [rango, setRango] = useState<[Date | null, Date | null]>([dayjs().startOf("year").toDate(), dayjs().toDate()]);
  const q = new URLSearchParams();
  if (rango[0]) q.set("desde", dayjs(rango[0]).format("YYYY-MM-DD"));
  if (rango[1]) q.set("hasta", dayjs(rango[1]).format("YYYY-MM-DD"));
  const consulta = q.toString();
  const { datos: r, error } = usarDatos<Resumen>(rango[0] && !rango[1] ? null : `/reportes/resumen?${consulta}`);

  const k = r?.kpis;
  const meses = (r?.por_mes ?? []).map((m) => ({ ...m, mes: nombreMes(m.mes), monto: Number(m.monto_aprobado) }));

  return (
    <Stack>
      <Group justify="space-between" align="flex-end">
        <div>
          <Title order={2}>Reportes de gestión</Title>
          <Text c="dimmed" size="sm">Solicitudes recibidas, aprobadas, rechazadas y escaladas en el periodo.</Text>
        </div>
        <Group align="flex-end">
          <DatePickerInput type="range" label="Periodo" value={rango} onChange={setRango} valueFormat="DD/MM/YYYY" w={260}
            allowSingleDateInRange />
          <Button variant="light" leftSection={<IconDownload size={16} />}
            onClick={() => accion(() => api.descargar(`/reportes/cotizaciones.csv?${consulta}`, "cotizaciones.csv"))}>Exportar CSV</Button>
        </Group>
      </Group>
      {error && <Alert color="red">{error}</Alert>}

      {k && (
        <>
          <SimpleGrid cols={{ base: 2, sm: 3, lg: 6 }}>
            <Kpi titulo="Recibidas" valor={k.recibidas} ayuda="Todas las solicitudes" />
            <Kpi titulo="Aprobadas" valor={k.aprobadas} ayuda="Enviadas al cliente" />
            <Kpi titulo="Rechazadas" valor={k.rechazadas} />
            <Kpi titulo="Escaladas" valor={k.escaladas} ayuda="Obras o fuera de catálogo" />
            <Kpi titulo="Pendientes" valor={k.pendientes} ayuda="En la bandeja" />
            <Kpi titulo="Tasa de aprobación" valor={k.tasa_aprobacion === null ? "—" : `${k.tasa_aprobacion} %`}
              ayuda="Aprobadas ÷ (aprob. + rechaz.)" />
          </SimpleGrid>
          <SimpleGrid cols={{ base: 1, sm: 3 }}>
            <Kpi titulo="Monto cotizado" valor={dinero(k.monto_cotizado)} ayuda="Con IGV" />
            <Kpi titulo="Monto aprobado" valor={dinero(k.monto_aprobado)} ayuda="Con IGV" />
            <Kpi titulo="Ticket promedio aprobado" valor={dinero(k.ticket_promedio)} />
          </SimpleGrid>

          {k.recibidas === 0 ? (
            <Alert color="blue">No hay solicitudes en el periodo elegido.</Alert>
          ) : (
            <>
              <SimpleGrid cols={{ base: 1, md: 2 }}>
                <Grafico titulo="Embudo comercial" sub="Cuántas solicitudes avanzan a cada etapa">
                  <BarChart h={240} data={r.embudo} dataKey="etapa" orientation="vertical" yAxisProps={{ width: 90 }}
                    xAxisProps={{ allowDecimals: false }} series={[{ name: "cantidad", label: "Solicitudes", color: "var(--serie-1)" }]}
                    gridAxis="none" barProps={{ radius: [0, 4, 4, 0], maxBarSize: 28 }} valueFormatter={(v) => `${v}`} />
                </Grafico>
                <Grafico titulo="Aprobadas y rechazadas por mes" sub="Cotizaciones con número, según su fecha de creación">
                  <BarChart h={240} data={meses} dataKey="mes" withLegend legendProps={{ verticalAlign: "top" }}
                    series={[{ name: "aprobadas", label: "Aprobadas", color: "var(--serie-1)" },
                      { name: "rechazadas", label: "Rechazadas", color: "var(--serie-2)" }]}
                    barProps={{ radius: [4, 4, 0, 0], maxBarSize: 40 }} barChartProps={{ barGap: 2 }} gridAxis="y"
                    yAxisProps={{ allowDecimals: false }} />
                </Grafico>
              </SimpleGrid>
              <Grafico titulo="Monto aprobado por mes (USD con IGV)">
                <BarChart h={220} data={meses} dataKey="mes" series={[{ name: "monto", label: "Monto aprobado", color: "var(--serie-1)" }]}
                  valueFormatter={(v) => dinero(v)} barProps={{ radius: [4, 4, 0, 0], maxBarSize: 40 }} gridAxis="y"
                  yAxisProps={{ width: 90 }} />
              </Grafico>
              <SimpleGrid cols={{ base: 1, md: 3 }}>
                <Grafico titulo="Estado actual de las cotizaciones">
                  <TablaDistribucion datos={r.estados} etiqueta={(e) => ESTADOS[e]?.etiqueta ?? e} />
                </Grafico>
                <Grafico titulo="Canal de entrada">
                  <TablaDistribucion datos={r.canales} etiqueta={(c) => ({ correo: "Correo", whatsapp: "WhatsApp", web: "Web" })[c] ?? c} />
                </Grafico>
                <Grafico titulo="Resultado al recibir">
                  <TablaDistribucion etiqueta={(x) => x}
                    datos={{ "Cotizadas": k.cotizadas, "Escaladas sin número": k.escaladas - (r.estados.escalada ?? 0),
                      "Datos incompletos": k.datos_incompletos, "Duplicadas": k.duplicadas }} />
                </Grafico>
              </SimpleGrid>
              <SimpleGrid cols={{ base: 1, md: 2 }}>
                <Grafico titulo="Clientes con más monto aprobado">
                  <Table.ScrollContainer minWidth={380}>
                    <Table fz="sm">
                      <Table.Thead><Table.Tr><Table.Th>Cliente</Table.Th><Table.Th ta="right">Cotiz.</Table.Th>
                        <Table.Th ta="right">Aprob.</Table.Th><Table.Th ta="right">Monto</Table.Th></Table.Tr></Table.Thead>
                      <Table.Tbody>
                        {r.top_clientes.map((c) => (
                          <Table.Tr key={c.empresa}><Table.Td>{c.empresa}</Table.Td><Table.Td ta="right">{c.cotizaciones}</Table.Td>
                            <Table.Td ta="right">{c.aprobadas}</Table.Td><Table.Td ta="right">{dinero(c.monto_aprobado)}</Table.Td></Table.Tr>
                        ))}
                      </Table.Tbody>
                    </Table>
                  </Table.ScrollContainer>
                </Grafico>
                <Grafico titulo="Servicios más cotizados">
                  <Table.ScrollContainer minWidth={380}>
                    <Table fz="sm">
                      <Table.Thead><Table.Tr><Table.Th>Paquete</Table.Th><Table.Th ta="right">Unidades</Table.Th></Table.Tr></Table.Thead>
                      <Table.Tbody>
                        {r.top_paquetes.map((p) => (
                          <Table.Tr key={p.id}><Table.Td>{p.nombre}</Table.Td><Table.Td ta="right">{p.unidades}</Table.Td></Table.Tr>
                        ))}
                      </Table.Tbody>
                    </Table>
                  </Table.ScrollContainer>
                </Grafico>
              </SimpleGrid>
            </>
          )}
        </>
      )}
    </Stack>
  );
}

import { Alert, Card, Select, SimpleGrid, Stack, Table, Text, Title } from "@mantine/core";
import { useState } from "react";

import { usarDatos } from "../usarDatos";
import { Kpi } from "./Inicio";

type Resultado = {
  version: string; casos: number; composicion: Record<string, number>; metricas: Record<string, number>;
  nodos: Record<string, { media_ms?: number; p95_ms?: number; pct_tiempo?: number } & Record<string, number>>;
  detalle: { id: string; tipo: string; ok: boolean; esperado: unknown; obtenido: unknown; nota: string }[];
};

export default function Calidad() {
  const { datos } = usarDatos<Resultado[]>("/calidad");
  const [sel, setSel] = useState<string | null>(null);
  if (!datos) return null;
  if (datos.length === 0) return <Alert>Corre <code>make evals</code> para generar los resultados de la suite.</Alert>;
  const r = datos.find((d) => d.version === sel) ?? datos[datos.length - 1];
  const fallos = r.detalle.filter((d) => !d.ok);

  return (
    <Stack>
      <Title order={2}>Calidad del agente</Title>
      <Select label="Versión evaluada" w={200} value={r.version} onChange={setSel} data={datos.map((d) => d.version)} />
      <Text size="sm" c="dimmed">{r.casos} casos · {Object.entries(r.composicion).map(([k, v]) => `${v} ${k}`).join(" · ")}</Text>
      <SimpleGrid cols={{ base: 2, sm: 3, lg: 5 }}>
        {Object.entries(r.metricas).map(([k, v]) => (
          <Kpi key={k} titulo={k.replace(/_/g, " ")} valor={`${v.toFixed(1)} %`} />
        ))}
      </SimpleGrid>
      <Card withBorder>
        <Text fw={600} mb="xs">Latencia por nodo</Text>
        <Table.ScrollContainer minWidth={400}>
          <Table fz="sm">
            <Table.Thead><Table.Tr><Table.Th>Nodo</Table.Th>
              {Object.keys(Object.values(r.nodos)[0] ?? {}).map((c) => <Table.Th key={c} ta="right">{c}</Table.Th>)}</Table.Tr></Table.Thead>
            <Table.Tbody>
              {Object.entries(r.nodos).map(([n, d]) => (
                <Table.Tr key={n}><Table.Td>{n}</Table.Td>
                  {Object.values(d).map((v, i) => <Table.Td key={i} ta="right">{typeof v === "number" ? v.toFixed(2) : String(v)}</Table.Td>)}
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Card>
      {fallos.length > 0 && (
        <Card withBorder>
          <Text fw={600} mb="xs">Casos que fallan</Text>
          {fallos.map((f) => (
            <Alert key={f.id} color="orange" mb="xs" title={`${f.id} · ${f.tipo}`}>
              <Text size="sm">{f.nota}</Text>
              <Text size="xs" c="dimmed">Esperado {JSON.stringify(f.esperado)} · obtenido {JSON.stringify(f.obtenido)}</Text>
            </Alert>
          ))}
        </Card>
      )}
    </Stack>
  );
}

import { Alert, Button, Card, Code, Grid, Group, SegmentedControl, Stack, Table, Text, Textarea, Title } from "@mantine/core";
import { useState } from "react";

import { api, Linea, Totales } from "../api";
import { dinero, RESULTADOS } from "../formato";
import { accion, usarDatos } from "../usarDatos";

type Resultado = {
  resultado: string; mensaje: string; decision?: string; motivo?: string; numero?: string;
  lineas?: Linea[]; totales?: Totales; alertas?: string[]; ext?: unknown;
};
type Catalogo = { paquetes: { id: string; nombre: string; precio_lista: number }[] };

const EJEMPLO = "Hola, soy de Cliente Agro S.A.C. (RUC 20000000001). Necesito mantenimiento preventivo de un variador de 45 kW y de su tablero eléctrico.";

export default function NuevaSolicitud() {
  const [texto, setTexto] = useState(EJEMPLO);
  const [canal, setCanal] = useState("correo");
  const [r, setR] = useState<Resultado | null>(null);
  const [enviando, setEnviando] = useState(false);
  const { datos: catalogo } = usarDatos<Catalogo>("/catalogo");

  const procesar = async () => {
    setEnviando(true);
    setR(await accion(() => api.post<Resultado>("/solicitudes", { texto, canal })));
    setEnviando(false);
  };
  const info = r ? RESULTADOS[r.resultado] ?? { titulo: r.resultado, color: "blue" } : null;

  return (
    <Stack>
      <Title order={2}>Nueva solicitud</Title>
      <Grid>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Card withBorder>
            <Stack>
              <SegmentedControl value={canal} onChange={setCanal} data={[{ label: "Correo", value: "correo" },
                { label: "WhatsApp", value: "whatsapp" }, { label: "Web", value: "web" }]} />
              <Textarea label="Texto de la solicitud del cliente" autosize minRows={5} value={texto}
                onChange={(e) => setTexto(e.currentTarget.value)} />
              <Group justify="flex-end">
                <Button onClick={procesar} loading={enviando} disabled={texto.trim().length < 10}>Procesar solicitud</Button>
              </Group>
            </Stack>
          </Card>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Card withBorder>
            <Text fw={600} mb="xs">Catálogo estándar (USD, sin IGV)</Text>
            <Table.ScrollContainer minWidth={280} mah={300}>
              <Table striped fz="sm">
                <Table.Tbody>
                  {catalogo?.paquetes.map((p) => (
                    <Table.Tr key={p.id}><Table.Td>{p.nombre}</Table.Td><Table.Td ta="right">{dinero(p.precio_lista)}</Table.Td></Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            </Table.ScrollContainer>
          </Card>
        </Grid.Col>
      </Grid>

      {r && info && (
        <Card withBorder>
          <Stack>
            <Alert color={info.color} title={info.titulo}>{r.mensaje}</Alert>
            {r.decision && <Text size="sm" c="dimmed">Decisión de la política: <b>{r.decision}</b> · {r.motivo}</Text>}
            {r.lineas && r.lineas.length > 0 && (
              <Table.ScrollContainer minWidth={480}>
                <Table>
                  <Table.Thead><Table.Tr><Table.Th>Paquete</Table.Th><Table.Th ta="right">Cant.</Table.Th>
                    <Table.Th ta="right">P. unitario</Table.Th></Table.Tr></Table.Thead>
                  <Table.Tbody>
                    {r.lineas.map((l) => (
                      <Table.Tr key={l.id}><Table.Td>{l.nombre}</Table.Td><Table.Td ta="right">{l.cantidad}</Table.Td>
                        <Table.Td ta="right">{dinero(l.precio_venta)}</Table.Td></Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
              </Table.ScrollContainer>
            )}
            {r.totales && (
              <Group justify="flex-end" gap="xl">
                <Text>Subtotal <b>{dinero(r.totales.subtotal)}</b></Text>
                <Text>IGV 18 % <b>{dinero(r.totales.igv)}</b></Text>
                <Text fz="lg">Total <b>{dinero(r.totales.total)}</b></Text>
              </Group>
            )}
            {r.alertas?.map((a) => <Alert key={a} color="orange">{a}</Alert>)}
            <details>
              <summary><Text span size="sm" c="dimmed">Ver datos extraídos</Text></summary>
              <Code block mt="xs">{JSON.stringify(r.ext, null, 2)}</Code>
            </details>
          </Stack>
        </Card>
      )}
    </Stack>
  );
}

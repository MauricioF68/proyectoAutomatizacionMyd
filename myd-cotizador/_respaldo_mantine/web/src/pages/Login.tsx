import { Alert, Button, Center, Paper, PasswordInput, Stack, Text, TextInput, Title } from "@mantine/core";
import { FormEvent, useState } from "react";

import { api, guardarSesion, Usuario } from "../api";

export default function Login({ alEntrar }: { alEntrar: (u: Usuario) => void }) {
  const [usuario, setUsuario] = useState("");
  const [clave, setClave] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const entrar = async (e: FormEvent) => {
    e.preventDefault();
    setEnviando(true);
    try {
      const r = await api.post<{ token: string; usuario: Usuario }>("/login", { usuario, clave });
      guardarSesion(r);
      alEntrar(r.usuario);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Center mih="100vh" bg="var(--mantine-color-myd-9)" p="md">
      <Paper component="form" onSubmit={entrar} p="xl" w="100%" maw={380} shadow="lg">
        <Stack>
          <div>
            <Title order={3}>MYD Controles Industriales</Title>
            <Text c="dimmed" size="sm">Cotizador de mantenimiento</Text>
          </div>
          {error && <Alert color="red">{error}</Alert>}
          <TextInput label="Usuario" value={usuario} onChange={(e) => setUsuario(e.currentTarget.value)} required autoFocus
            autoComplete="username" />
          <PasswordInput label="Contraseña" value={clave} onChange={(e) => setClave(e.currentTarget.value)} required
            autoComplete="current-password" />
          <Button type="submit" loading={enviando} fullWidth>Ingresar</Button>
        </Stack>
      </Paper>
    </Center>
  );
}

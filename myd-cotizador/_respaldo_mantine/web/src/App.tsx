import { ActionIcon, AppShell, Badge, Burger, Group, NavLink, Text, Title, Tooltip, useMantineColorScheme } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import {
  IconCalendarEvent, IconChartBar, IconGauge, IconHome, IconInbox, IconListDetails, IconLogout, IconMoon, IconPlus, IconSun,
} from "@tabler/icons-react";
import { useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";

import { guardarSesion, sesion, Usuario } from "./api";
import Agenda from "./pages/Agenda";
import Bandeja from "./pages/Bandeja";
import Calidad from "./pages/Calidad";
import Inicio from "./pages/Inicio";
import Login from "./pages/Login";
import NuevaSolicitud from "./pages/NuevaSolicitud";
import Registro from "./pages/Registro";
import Reportes from "./pages/Reportes";
import { puede } from "./roles";

const MENU = [
  { ruta: "/", etiqueta: "Inicio", icono: IconHome },
  { ruta: "/nueva", etiqueta: "Nueva solicitud", icono: IconPlus },
  { ruta: "/bandeja", etiqueta: "Bandeja de aprobación", icono: IconInbox },
  { ruta: "/agenda", etiqueta: "Aceptación y agenda", icono: IconCalendarEvent },
  { ruta: "/registro", etiqueta: "Registro y trazabilidad", icono: IconListDetails },
  { ruta: "/reportes", etiqueta: "Reportes", icono: IconChartBar, rol: "aprobador" as const },
  { ruta: "/calidad", etiqueta: "Calidad del agente", icono: IconGauge },
];

export default function App() {
  const [usuario, setUsuario] = useState<Usuario | null>(sesion()?.usuario ?? null);
  const [abierto, { toggle, close }] = useDisclosure();
  const { colorScheme, toggleColorScheme } = useMantineColorScheme();
  const ubicacion = useLocation();
  const navegar = useNavigate();

  if (!usuario) {
    return (
      <Routes>
        <Route path="*" element={<Login alEntrar={(u) => { setUsuario(u); navegar("/"); }} />} />
      </Routes>
    );
  }

  const salir = () => {
    guardarSesion(null);
    setUsuario(null);
    navegar("/login");
  };

  return (
    <AppShell header={{ height: 60 }} navbar={{ width: 250, breakpoint: "sm", collapsed: { mobile: !abierto } }} padding="md">
      <AppShell.Header bg="myd.9" c="white" style={{ borderBottom: 0 }}>
        <Group h="100%" px="md" justify="space-between" wrap="nowrap">
          <Group gap="sm" wrap="nowrap">
            <Burger opened={abierto} onClick={toggle} hiddenFrom="sm" size="sm" color="white" aria-label="Menú" />
            <Title order={4} c="white" style={{ whiteSpace: "nowrap" }}>MYD · Cotizador</Title>
            <Badge variant="white" color="myd" visibleFrom="xs">{usuario.tenant_id}</Badge>
          </Group>
          <Group gap="xs" wrap="nowrap">
            <Text size="sm" visibleFrom="sm">{usuario.nombre} · {usuario.rol}</Text>
            <Tooltip label="Cambiar tema">
              <ActionIcon variant="subtle" color="white" onClick={toggleColorScheme} aria-label="Cambiar tema">
                {colorScheme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
              </ActionIcon>
            </Tooltip>
            <Tooltip label="Cerrar sesión">
              <ActionIcon variant="subtle" color="white" onClick={salir} aria-label="Cerrar sesión"><IconLogout size={18} /></ActionIcon>
            </Tooltip>
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="sm">
        {MENU.filter((m) => !m.rol || puede(usuario, m.rol)).map((m) => (
          <NavLink key={m.ruta} label={m.etiqueta} leftSection={<m.icono size={18} />} active={ubicacion.pathname === m.ruta}
            onClick={() => { navegar(m.ruta); close(); }} />
        ))}
        <Text size="xs" c="dimmed" mt="auto">Datos ficticios únicamente (invariante 7).</Text>
      </AppShell.Navbar>

      <AppShell.Main>
        <Routes>
          <Route path="/" element={<Inicio usuario={usuario} />} />
          <Route path="/nueva" element={<NuevaSolicitud />} />
          <Route path="/bandeja" element={<Bandeja usuario={usuario} />} />
          <Route path="/agenda" element={<Agenda usuario={usuario} />} />
          <Route path="/registro" element={<Registro />} />
          <Route path="/reportes" element={puede(usuario, "aprobador") ? <Reportes /> : <Navigate to="/" />} />
          <Route path="/calidad" element={<Calidad />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </AppShell.Main>
    </AppShell>
  );
}

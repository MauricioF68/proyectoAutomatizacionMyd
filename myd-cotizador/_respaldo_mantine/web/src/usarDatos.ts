import { notifications } from "@mantine/notifications";
import { useCallback, useEffect, useState } from "react";

import { api } from "./api";

/** Carga una ruta GET de la API y expone `recargar` para refrescar tras una acción. */
export function usarDatos<T>(ruta: string | null) {
  const [datos, setDatos] = useState<T | null>(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const recargar = useCallback(async () => {
    if (!ruta) return;
    setCargando(true);
    try {
      setDatos(await api.get<T>(ruta));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCargando(false);
    }
  }, [ruta]);

  useEffect(() => {
    recargar();
  }, [recargar]);

  return { datos, cargando, error, recargar };
}

/** Muestra el resultado de una acción como notificación y devuelve si salió bien. */
export async function accion<T>(fn: () => Promise<T>, exito?: (r: T) => string): Promise<T | null> {
  try {
    const r = await fn();
    if (exito) notifications.show({ color: "green", message: exito(r) });
    return r;
  } catch (e) {
    notifications.show({ color: "red", title: "No se pudo completar", message: (e as Error).message });
    return null;
  }
}

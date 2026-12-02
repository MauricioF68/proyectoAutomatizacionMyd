import type { Usuario } from "./api";

// Solo decide qué se MUESTRA. Quien realmente autoriza es la API (requiere() en src/myd/api/main.py).
const NIVEL = { vendedor: 1, aprobador: 2, admin: 3 } as const;
export const puede = (u: Usuario, minimo: keyof typeof NIVEL) => NIVEL[u.rol] >= NIVEL[minimo];

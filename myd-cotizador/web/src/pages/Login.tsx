import { useState } from "react";
import { Aviso, Boton, Entrada, Etiqueta } from "../components/ui";
import { api, sesion, type Usuario } from "../lib/api";

export default function Login() {
  const [usuario, setUsuario] = useState("");
  const [clave, setClave] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);
  const entrar = async (e: React.FormEvent) => {
    e.preventDefault();
    setCargando(true);
    try {
      const r = await api.post<{ token: string; usuario: Usuario }>("/auth/login", { usuario, clave });
      sesion.guardar(r.token, r.usuario);
      location.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setCargando(false);
    }
  };
  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-marca-700 to-marca-500 p-4">
      <form onSubmit={entrar} className="w-full max-w-sm rounded-2xl bg-white p-8 shadow-xl">
        <p className="text-xl font-semibold text-marca-700">MYD Cotizador</p>
        <p className="mb-6 text-sm text-slate-500">Cotizaciones automatizadas con aprobación humana</p>
        <div className="space-y-4">
          <div><Etiqueta>Usuario</Etiqueta><Entrada value={usuario} onChange={(e) => setUsuario(e.target.value)} autoFocus /></div>
          <div><Etiqueta>Clave</Etiqueta><Entrada type="password" value={clave} onChange={(e) => setClave(e.target.value)} /></div>
          {error && <Aviso tono="red">{error}</Aviso>}
          <Boton className="w-full" cargando={cargando} type="submit">Entrar</Boton>
        </div>
      </form>
    </div>
  );
}

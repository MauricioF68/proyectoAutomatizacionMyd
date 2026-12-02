import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./index.css";
import Layout from "./components/Layout";
import { Avisos } from "./components/ui";
import { sesion } from "./lib/api";
import Agenda from "./pages/Agenda";
import Aprobacion from "./pages/Aprobacion";
import Bandeja from "./pages/Bandeja";
import Catalogo from "./pages/Catalogo";
import Inicio from "./pages/Inicio";
import Login from "./pages/Login";
import Reportes from "./pages/Reportes";
import Trazabilidad from "./pages/Trazabilidad";

function App() {
  if (!sesion.leer()) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Inicio />} />
        <Route path="aprobacion" element={<Aprobacion />} />
        <Route path="aprobacion/:numero" element={<Aprobacion />} />
        <Route path="bandeja" element={<Bandeja />} />
        <Route path="correos" element={<Navigate to="/bandeja" replace />} />
        <Route path="agenda" element={<Agenda />} />
        <Route path="reportes" element={<Reportes />} />
        <Route path="catalogo" element={<Catalogo />} />
        <Route path="trazabilidad" element={<Trazabilidad />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Route>
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter><App /><Avisos /></BrowserRouter>
  </StrictMode>,
);

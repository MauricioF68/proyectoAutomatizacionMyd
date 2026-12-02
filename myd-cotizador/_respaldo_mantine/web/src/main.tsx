import "@mantine/core/styles.css";
import "@mantine/dates/styles.css";
import "@mantine/charts/styles.css";
import "@mantine/notifications/styles.css";
import "dayjs/locale/es";
import "./graficos.css";

import { createTheme, MantineProvider } from "@mantine/core";
import { DatesProvider } from "@mantine/dates";
import { Notifications } from "@mantine/notifications";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App from "./App";

// Azul corporativo de MYD (el mismo #1f3a5f del panel Streamlit) como color principal.
const tema = createTheme({
  primaryColor: "myd",
  primaryShade: { light: 8, dark: 5 },
  colors: {
    myd: ["#eef3f9", "#dbe4ef", "#b3c6dd", "#88a6cb", "#648bbb", "#4d7ab2", "#3f6fae", "#305e99", "#26538a", "#1f3a5f"],
  },
  fontFamily: "Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
  defaultRadius: "md",
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <MantineProvider theme={tema} defaultColorScheme="auto">
      <DatesProvider settings={{ locale: "es", firstDayOfWeek: 1 }}>
        <Notifications position="top-right" />
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </DatesProvider>
    </MantineProvider>
  </React.StrictMode>,
);

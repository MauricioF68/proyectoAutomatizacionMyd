# Propuesta · Bandeja de solicitudes (rediseño de "Correos y respuestas")

Estado: **aprobada por Mauricio e implementada (01/12/2026)**, variante 2.1-B. Ver validación en [05_validacion.md](05_validacion.md).
Origen: pruebas con correos reales (Mauricio). Captura del módulo actual: lista plana de correos con la clasificación
técnica a la vista y, arriba, un bloque aparte de "Respuestas por aprobar".

## 1. Qué falla hoy (diagnóstico)

| # | Problema | Por qué molesta |
|---|---|---|
| P1 | Dos bloques sin relación: arriba las respuestas, abajo los correos. | No se sabe qué respuesta corresponde a qué correo; hay que cruzarlo de memoria. |
| P2 | Por defecto se ven **todos** los correos (publicidad, avisos de Google, rebotes). | Lo importante (las solicitudes) se pierde entre el ruido. |
| P3 | Se muestra la clasificación técnica y la confianza ("Solicitud 0.90", "Dudoso 0.60"). | Es dato del modelo, no del negocio. El usuario quiere saber **qué tiene que hacer**, no cómo se clasificó. |
| P4 | El resultado es un texto suelto ("datos incompletos", "error") o un enlace a otra página. | Para ver qué se cotizó hay que saltar a Aprobación y perder el contexto del correo. |
| P5 | El correo se abre como una fila desplegable con texto plano. | No se ve lado a lado lo que pidió el cliente y lo que entendió el sistema. |
| P6 | "Reclasificar…" aparece en casi todas las filas. | Una acción excepcional se ve como si fuera la principal. |
| P7 | No hay vista previa de lo que se va a enviar antes de aprobar (desde este módulo). | No se sabe "cómo y qué se cotizó" antes de mandar. |

## 2. Propuesta: una bandeja de trabajo, no una lista de correos

Idea central: **cada correo de cliente es un caso** con un estado de negocio y una acción siguiente.
La pantalla se ordena por "qué tengo que hacer", al estilo de una bandeja de correo con panel de lectura.

### 2.1 Distribución (escritorio)

```
┌ Bandeja de solicitudes ───────────────────────────────────────────── [⟳ Revisar bandeja] ┐
│ [Solicitudes 5] [Aceptaciones 1] [Por revisar 2] [Otros 4]      Buscar: [cliente, RUC, DT] │
├──────────────────────────────┬────────────────────────────────────────────────────────────┤
│ ● Agroindustrial Los Andes   │ Agroindustrial Los Andes Demo S.A.C. · RUC 20610000011     │
│   Mantenimiento variadores   │ mauricio…@gmail.com · 01-dic 02:28 · DT-26-204             │
│   [Esperando tu aprobación]  │ ─────────────────────────────────────────────────────────── │
│   USD 2,973.60 · hace 2 h    │ ┌ Lo que pidió el cliente ─┐ ┌ Lo que entendió el sistema ─┐│
│                              │ │ (cuerpo del correo,       │ │ Equipo   Servicio  Pot. Cant ││
│ ○ Azucarera Norte Ficticia   │ │  con el texto original)   │ │ Variador Preventivo 45kW  2  ││
│   URGENTE variador…          │ │                           │ │ Ciudad: Pacasmayo · Urgente: no││
│   [Esperando tu aprobación]  │ └───────────────────────────┘ └──────────────────────────────┘│
│   USD 597.08 · urgente       │ ┌ Cotización propuesta ─────────────────────────────────────┐│
│                              │ │ Línea                       Cant  P. lista  P. venta  Sub ││
│ ○ (sin empresa)              │ │ Mant. preventivo variador…   2    1,260.00  1,260.00 2,520││
│   Consulta precio            │ │                     Subtotal 2,520.00 · IGV 453.60        ││
│   [Falta información]        │ │                     TOTAL USD 2,973.60                    ││
│                              │ │ ⚠ Revisión completa: total mayor a USD 2,500              ││
│                              │ └───────────────────────────────────────────────────────────┘│
│                              │ [👁 Vista previa PDF] [✎ Ajustar precios] [✕ Rechazar]       │
│                              │                                  [✓ Aprobar y enviar]      │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

- **Izquierda:** lista de casos (tarjetas compactas): empresa (o remitente si no hay), asunto, **estado de negocio** y
  monto. Los no leídos/pendientes en negrita con punto.
- **Derecha:** el caso abierto, con todo lo necesario para decidir sin cambiar de página.
- **Móvil:** la lista ocupa la pantalla; al tocar un caso se abre el detalle a pantalla completa con botón "← Volver".

### 2.1-B Variante elegida por Mauricio (01/12/2026): tabla + botón "👁 Ver" + modal con todo dentro

Reemplaza el panel lateral de 2.1. Mismas pestañas, estados y contenido. **Sin menú ⋮**: cada fila tiene un solo
botón **👁 Ver**; todas las acciones viven dentro del modal.

```
┌ Bandeja de solicitudes ─────────────────────────────────────────────── [⟳ Revisar bandeja] ┐
│ [Solicitudes 5] [Aceptaciones 1] [Por revisar 2] [Otros 3]        Buscar: [cliente, RUC, DT] │
├───────────┬──────────────────────────┬──────────────────────┬─────────────┬─────────────┬───────┤
│ Recibido  │ Cliente                  │ Pedido               │ Estado      │ Total       │       │
├───────────┼──────────────────────────┼──────────────────────┼─────────────┼─────────────┼───────┤
│ hace 2 h  │ Agroindustrial Los Andes │ 2 variadores 45 kW   │ ● Por       │ USD 2,973.60│ 👁 Ver │
│           │ RUC 20610000011          │ preventivo·Pacasmayo │   aprobar   │ DT-26-204   │       │
│ hace 2 h  │ Azucarera Norte Ficticia │ Variador 75 kW       │ ● Por       │ USD   597.08│ 👁 Ver │
│           │ RUC 20610000012          │ correctivo·URGENTE   │   aprobar   │ DT-26-205   │       │
│ hace 2 h  │ mauricio…@gmail.com      │ Tableros (sin datos) │ ● Falta     │     —       │ 👁 Ver │
│           │                          │                      │ información │             │       │
└───────────┴──────────────────────────┴──────────────────────┴─────────────┴─────────────┴───────┘
```

**Modal "Ver"** (ancho ~1000 px; pantalla completa en móvil). Se abre en el **mensaje del cliente**:

```
┌ DT-26-204 · Agroindustrial Los Andes Demo S.A.C. · ● Por aprobar ──────────────────── [✕] ┐
│ [✉ Mensaje] [📄 Cotización] [🕘 Trazabilidad]                                              │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│ ✉ Mensaje: correo original (de, asunto, fecha, cuerpo) | lo que entendió el sistema         │
│ 📄 Cotización: líneas (lista / venta), subtotal, IGV 18 %, total, alertas, motivo,          │
│               botón "Vista previa PDF" (el PDF exacto que recibirá el cliente)              │
│ 🕘 Trazabilidad: línea de tiempo de eventos (llegó, clasificó, decidió, aprobó, envió…)     │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│ [✕ Rechazar]   [✎ Editar precios]                                  [✓ Aprobar y enviar]    │
└────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Pie fijo** con las acciones, visibles desde cualquier pestaña del modal; solo aparecen las válidas para el estado.
- **✎ Editar precios** salta a la pestaña Cotización y vuelve editable el precio de venta; si difiere del de lista
  pide motivo (invariante 5); [Guardar cambios] regenera totales y vista previa PDF.
- **✕ Rechazar** pide el motivo y confirma. **✓ Aprobar y enviar** confirma destinatario, total y adjunto.
- En "Falta información" la pestaña Cotización se reemplaza por **✉ Respuesta** (texto editable) y el pie muestra
  [Descartar] [Enviar pedido de datos]. En "Por revisar" el pie muestra [Es solicitud] [Es aceptación] [No es de trabajo].
- En móvil la tabla pasa a tarjetas con el mismo botón 👁 Ver.

### 2.2 Pestañas (filtro por defecto = Solicitudes)

| Pestaña | Qué incluye | Por defecto |
|---|---|---|
| **Solicitudes** | Correos clasificados como solicitud (con o sin cotización). | ✅ abierta al entrar |
| **Aceptaciones** | Clientes que aceptaron; enlaza con la agenda. | |
| **Por revisar** | Dudosos y correos con error. Aquí, y solo aquí, va "¿Qué es este correo?" (reclasificar). | |
| **Otros** | No relacionados (publicidad, avisos, rebotes). Solo consulta. | |

Cada pestaña muestra un contador. "Por revisar" en ámbar si tiene algo, para que no se olvide.

**Dudosos y no relacionados (detalle):**
- *Por revisar* (dudosos y errores): al abrir uno se ve el correo y el motivo de la duda, con tres botones claros
  en lugar del desplegable: **Es una solicitud** (se cotiza), **Es una aceptación** (pasa a agenda) y
  **No es de trabajo** (se mueve a Otros). Un error trae además **Reintentar**. Cuando se resuelve, sale de la pestaña.
- *Otros* (no relacionados): solo consulta, en una lista compacta (remitente, asunto, fecha). Agrupados por tipo:
  publicidad, avisos automáticos y **rebotes de envío** (estos con un aviso, porque indican un correo mal escrito).
  Cada uno tiene **Rescatar como solicitud** por si el modelo se equivocó. Nunca se borran (invariante 15).

### 2.3 Estados de negocio (reemplazan "Solicitud 0.90")

| Estado visible | Viene de | Acción principal |
|---|---|---|
| Esperando tu aprobación | cotización en borrador (rápido o revisión) | Aprobar y enviar |
| Falta información | `datos_incompletos` + respuesta pendiente | Revisar y enviar pedido de datos / Completar datos y cotizar |
| Escalada (obra / fuera de catálogo) | decisión ESCALAR | Asignar a ingeniería / responder manualmente |
| Duplicada | cotización ya enviada al mismo cliente | Enviar aviso de duplicado o descartar |
| Enviada · esperando respuesta | estado enviada | (ninguna; ver PDF) |
| Aceptada / Agendada | estados aceptada / agendada | Confirmar visita (enlace a Agenda) |
| Rechazada | estado rechazada | (ninguna) |
| Error al procesar | estado error | Reintentar |

La clasificación y la confianza **no desaparecen** (trazabilidad, invariante 8): pasan a un detalle discreto
("ⓘ Clasificado por el modelo como solicitud, confianza 0.95 — motivo…") dentro del caso.

### 2.4 Panel del caso: tres bloques y una barra de acciones

1. **Lo que pidió el cliente**: correo original (asunto, remitente, fecha, cuerpo). Se muestra como texto, nunca como
   HTML interpretado (invariante 10).
2. **Lo que entendió el sistema**: empresa, RUC, ciudad, urgencia y la tabla de ítems extraídos. Si falta un dato,
   se marca en rojo ("RUC: falta"). Así se ve de un vistazo si el modelo entendió bien.
3. **Según el estado:**
   - *Esperando aprobación* → **cotización propuesta**: líneas (precio de lista vs. precio de venta), subtotal, IGV 18 %,
     total, alertas y motivo de la decisión. Botón **Vista previa PDF** (el mismo PDF que recibirá el cliente, con
     numeración DT-26-### y "Pág. X de Y").
   - *Falta información* → la **respuesta propuesta** al cliente, editable, con "Enviar pedido de datos" y, como
     alternativa, **"Completar datos y cotizar"**: un formulario con los campos que faltan (RUC, cantidad, ciudad,
     potencia) que genera la cotización sin esperar al cliente si el vendedor ya los conoce por teléfono.
   - *Escalada* → motivo del escalamiento y respuesta manual sugerida. No se muestra ningún precio (invariante 4).
   - *Duplicada* → enlace a la cotización original y la respuesta de aviso.

**Barra de acciones** (fija abajo del panel, siempre visible): solo las acciones válidas para ese estado.
Toda acción que envía algo abre una **confirmación con vista previa** ("Se enviará a X con el PDF DT-26-204 · Total
USD 2,973.60") antes de enviar (invariantes 3 y 14).

### 2.5 Flujo "responder con vista previa" (lo que pediste)

```
Abrir caso → revisar "lo que entendió" → ver cotización propuesta → [Vista previa PDF]
   → (opcional) Ajustar precios → la vista previa se regenera con los nuevos precios
   → [Aprobar y enviar] → modal: destinatario, asunto, cuerpo del correo editable + PDF adjunto
   → Confirmar → estado pasa a "Enviada · esperando respuesta"
```

Si se cambia un precio de venta respecto al de lista, la alerta "precio de venta ≠ precio de lista" se muestra en
la vista previa y exige motivo (invariante 5).

### 2.6 Detalles de experiencia

- Fechas relativas ("hace 2 h") con la fecha exacta al pasar el mouse.
- Montos siempre en USD con separador de miles; urgencia y zona como etiquetas pequeñas.
- Al aprobar o descartar, el caso pasa al siguiente pendiente automáticamente (flujo continuo).
- Atajos de teclado opcionales: ↑/↓ moverse, A aprobar (con confirmación), P vista previa.
- Las respuestas de "pedir datos", "duplicado" y "rechazo" dejan de ser un bloque aparte: viven **dentro del caso**.
- El badge del menú lateral muestra cuántos casos esperan una acción.

## 3. Qué hay que hacer para implementarlo (estimación; nada hecho aún)

Lo que **ya existe** y se reutiliza: `GET /api/correos`, `GET /api/cotizaciones/{n}` (líneas, totales, alertas,
eventos), `GET /api/cotizaciones/{n}/pdf` (vista previa), `POST /api/cotizaciones/{n}/revision` (aprobar, rechazar,
ajustar precios), `GET/POST /api/respuestas`, `POST /api/solicitudes`, el modal y los componentes de `ui.tsx`.

| Tarea | Capa | Tamaño |
|---|---|---|
| T1. `GET /api/bandeja?pestaña=…` que devuelva cada caso ya unido: correo + cotización (si hay) + respuesta pendiente (enlazada por `respuestas.ref` / número) + estado de negocio + contadores por pestaña. | API | M |
| T2. Exponer la extracción (`datos`) de la cotización en el detalle, con los campos faltantes marcados. | API | S |
| T3. Página `Bandeja.tsx` con lista + panel + pestañas; reemplaza `Correos.tsx` (la ruta `/correos` redirige). | Web | L |
| T4. Componentes `CasoDetalle`, `CotizacionPropuesta`, `RespuestaPropuesta`, `ConfirmarEnvio` (reutilizan la tabla de líneas de `Aprobacion.tsx`). | Web | M |
| T5. "Completar datos y cotizar": formulario que reenvía la solicitud con los datos completados por el vendedor. | API + Web | M |
| T6. Pruebas: test de API para T1 (estados y contadores con datos ficticios), build web sin errores, `make test` y `make evals` sin regresión. | QA | S |

Orden sugerido: T1 → T2 → T3/T4 → T6 → T5 (T5 puede quedar para una segunda entrega).

## 4. Decisiones que necesito del equipo

1. ¿"Aprobación de cotizaciones" se mantiene como página aparte (para buscar históricos) o se fusiona con la bandeja?
   Recomendación: mantenerla como **histórico/buscador** y que el trabajo diario se haga en la bandeja.
2. ¿"Completar datos y cotizar" entra en esta entrega o en la siguiente?
3. ¿Mostramos la confianza del modelo a todos los roles o solo a administrador?
   Recomendación: solo administrador (y siempre en Trazabilidad).

## 5. Hallazgo aparte de las pruebas (no es de interfaz)

Los dos "Delivery Status Notification (Failure)" que aparecen en la bandeja son **rebotes de las invitaciones de
Google Calendar** enviadas a los técnicos de la semilla (`tecnico1@example.com`, `tecnico3@example.com`), que no
existen. No se envió nada a clientes. Para la operación real hay que cargar los correos verdaderos de los técnicos o
no invitar a técnicos sin correo válido.

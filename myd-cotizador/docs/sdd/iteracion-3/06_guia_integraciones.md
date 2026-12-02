# 06 · Guía: conectar Gmail, Google Calendar y el modelo real

Tiempo: unos 30 minutos. Ninguna clave se escribe en el código ni se sube a git.

## 1. Cuenta y proyecto de Google
1. Crea una cuenta de Gmail **solo para pruebas** (y usa otra tuya como "cliente").
2. En https://console.cloud.google.com, con esa cuenta, crea el proyecto `myd-cotizador`.
3. *APIs y servicios → Biblioteca*: activa **Gmail API**, **Google Calendar API** y **Cloud Pub/Sub API**.
4. *Pantalla de consentimiento de OAuth*: tipo **Externo**, nombre "MYD Cotizador", tu correo de soporte; en **Usuarios de prueba** agrega la cuenta de Gmail de prueba.
5. *Credenciales → Crear credenciales → ID de cliente de OAuth → App de escritorio*. Descarga el JSON, renómbralo `credentials.json` y guárdalo en `secretos/`.

## 2. Aviso inmediato de Gmail (Pub/Sub)
1. En *Pub/Sub → Temas* crea `myd-gmail`, con una suscripción **pull** `myd-gmail-sub`.
2. En los permisos del tema agrega la cuenta `gmail-api-push@system.gserviceaccount.com` con el rol **Publicador de Pub/Sub**.

## 3. Clave del modelo
- Gemini: https://aistudio.google.com → *Get API key*. Va en `.env` como `GOOGLE_API_KEY`.
- Respaldo opcional con Claude: clave de https://console.anthropic.com en `ANTHROPIC_API_KEY`.

## 4. `.env`
Copia `.env.example` a `.env` y cambia:
```
MYD_MODELO=google_genai:gemini-2.5-flash
GOOGLE_API_KEY=...
MYD_CORREO=gmail
MYD_CALENDARIO=google
MYD_GCP_PROYECTO=<id del proyecto de Google Cloud>
MYD_JWT_SECRETO=<python -c "import secrets;print(secrets.token_urlsafe(48))">
MYD_USUARIOS_INICIALES=mauricio:administrador:<clave>,aprobador:aprobador:<clave>
```

## 5. Autorizar y arrancar
```
pip install -r requirements.txt
python scripts/autorizar_google.py        # una vez: abre el navegador y crea secretos/token.json
python scripts/escuchar_gmail.py          # terminal 1: lector de la bandeja (aviso al llegar)
python scripts/api.py                     # terminal 2: API en http://localhost:8010
cd web && npm install && npm run dev      # terminal 3: interfaz en http://localhost:5173
```
Para producción local sin `npm run dev`: `cd web && npm run build` y la API sirve la interfaz en http://localhost:8010.

En modo de prueba, Google vence la autorización cada 7 días: vuelve a correr `autorizar_google.py`.

## 6. Probar sin cuentas reales
Con `MYD_CORREO=simulado` y `MYD_CALENDARIO=simulado`: `python scripts/demo.py` carga correos y cotizaciones ficticias; los "enviados" quedan en `salida/enviados/*.eml`.

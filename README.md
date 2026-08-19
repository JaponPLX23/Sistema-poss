# 🐔 Alitas Mix POS

Sistema de punto de venta para un restaurante de alitas: pedidos de
mostrador y de mesa, un hub unificado de pedidos, mesas, cuadre de
caja, integración con Rappi, impresión de tickets/comandas ESC/POS, y
una IA que toma pedidos por WhatsApp y los monta directo al sistema.

Hay **dos formas de correrlo**, sobre la misma base de datos:

- **🌐 `webapp.py` (recomendada)** — una página web con login de
  Google: un administrador agrega los correos de jefes y meseros, y
  cada quien entra con su propia cuenta, con su propio límite de lo
  que puede hacer. Se abre desde el celular o cualquier computador en
  la misma red. Es la que conviene si quieres venderlo como SaaS o que
  varias personas lo usen a la vez.
- **🖥️ `main.py` (alternativa de escritorio)** — la app original, en
  una sola ventana de Windows, con modo Administrador/Empleado por PIN
  compartido en vez de cuentas individuales.

Ambas leen y escriben la misma `alitas_mix.db`, así que puedes usar la
que te sirva en cada momento sin perder nada.

## 🌐 Versión web — cómo arrancarla

```powershell
pip install -r requirements.txt
<python webapp.py>
```

Se abre en `http://localhost:8080` (o `http://<ip-del-computador>:8080`
desde el celular de un mesero, en la misma red Wi-Fi).

### Login con Google — cómo configurarlo

1. Ve a [console.cloud.google.com](https://console.cloud.google.com) →
   crea un proyecto (o usa uno existente) → "APIs & Services" →
   "Credentials" → "Create OAuth client ID" → tipo **Web application**.
2. En "Authorized redirect URIs" agrega: `http://localhost:8080/auth/callback`
   (y, cuando lo despliegues a un dominio real, agrega también esa URL).
3. Copia el Client ID y el Client Secret a tu `.env`:
   ```
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   ```
4. Pon tu propio correo en `ADMIN_EMAILS_INICIALES` en el `.env` — la
   primera vez que entres con ese correo, quedas como administrador
   automáticamente. Después de eso, agregas al resto de jefes y
   meseros desde la pestaña **Usuarios** (no hace falta tocar el `.env`
   de nuevo).

**Nadie más puede entrar aunque tenga cuenta de Google** — solo los
correos que ya agregaste en Usuarios, y con el rol que tú les diste:

| | Empleado / mesero | Administrador / jefe |
|---|---|---|
| Inicio, Nuevo pedido, Pedidos, Mesas (usar) | ✓ | ✓ |
| Cancelar/devolver un pedido, cambiar de mesa | ✓ | ✓ |
| Inventario, Reportes, Cuadre de Caja | — | ✓ |
| Crear/eliminar mesas, organizar por zona | — | ✓ |
| Pestaña Usuarios (quién entra y con qué rol) | — | ✓ |

Estos límites están puestos en el servidor, no solo escondidos del
menú — un mesero que adivine la URL de una página de administrador
recibe un error 403, no la página.

### Pantalla de Cocina (KDS) en la versión web

Ya viene integrada: el enlace "🖥 Cocina (KDS)" en la barra lateral
abre `/cocina` en una pestaña aparte — pantalla negra con rojo,
cronómetro en vivo por pedido, sin necesitar login (es una pantalla
compartida, no la cuenta de una persona).

### Desplegarla de verdad (no solo en tu red local)

Para que jefes/meseros entren desde cualquier lado (no solo la misma
Wi-Fi), `webapp.py` necesita correr en un servidor con IP pública o
dominio — un VPS pequeño, Railway, Render, etc. — y agregar esa URL a
los "Authorized redirect URIs" de Google. La impresora térmica seguiría
conectada al computador del local, así que si despliegas en la nube
necesitarás un puente (agente local) entre el servidor y la impresora;
mientras tanto, imprimir sigue funcionando perfecto corriendo
`webapp.py` en el mismo computador del local y accediendo por Wi-Fi.

---

## 🖥️ Versión de escritorio — qué incluye

- **Inicio** — panel de llegada: mesas libres, pedidos que necesitan
  atención y ventas del día, de un vistazo.
- **Nuevo pedido** — pantalla de venta en mostrador, para llevar, o para
  una mesa. Menú en grilla con la mecánica de "mix": cada combo permite
  mezclar hasta N salsas (1 por cada 5 alitas) — y ahora repartiendo
  piezas exactas por salsa ("6 bbq y 6 búfalo", o la mitad y mitad),
  más si van bañadas o con la salsa aparte. Un chip de color por salsa
  se repite en el carrito, el ticket y la comanda de cocina. Si el
  pedido es para una mesa, se manda a cocina sin cobrar todavía; si no,
  se cobra de una vez (con método de pago, propina y descuento).
- **Pedidos** — hub unificado: los pedidos de mostrador, mesa, Rappi y
  WhatsApp caen en la misma lista, con flujo de estados (nuevo → en
  preparación → listo → entregado), cancelar (con confirmación) y
  devolver un pedido ya cobrado (pide el motivo, queda registrado).
- **Mesas** — estado en vivo por colores (libre / ocupada / por
  cobrar), agrupadas por zona. Cualquiera puede abrir una mesa, cambiar
  un pedido de mesa, pedir la cuenta o cobrar; solo el administrador
  puede crear, eliminar o reorganizar las mesas por zona.
- **Inventario**, **Reportes** y **Cuadre de Caja** — solo modo
  administrador (ver más abajo). Cuadre de Caja suma lo cobrado por
  cada medio de pago (Efectivo, Nequi, Daviplata, Bancolombia,
  Datáfono) y deja registrar el cierre del día: fondo inicial, efectivo
  contado, y la diferencia contra lo que el sistema esperaba — con
  historial de cierres.
- **Simulador Rappi** — genera pedidos de ejemplo con el menú real
  (ver más abajo por qué es un simulador y no la API real).
- **WhatsApp IA** — un chat de prueba donde escribes como si fueras el
  cliente ("quiero 9 alitas mix, 6 bbq y 6 picantes, salsa aparte, para
  la Cra 45...") y la IA arma el pedido, valida cada producto/salsa
  contra el menú real (nunca inventa precios ni reparte piezas que no
  cuadren), y si falta algo te lo pregunta antes de confirmar. Usa el
  mismo código que el servidor de WhatsApp real.
- **Impresión** — tickets de cliente y comandas de cocina por ESC/POS
  (USB, red o serial), con salsas, presentación, propina/descuento y
  mesa. Sin impresora conectada, sigue funcionando en "modo simulación"
  (se ve en la consola exactamente lo que habría salido impreso).
- **Pantalla de Cocina (KDS)** — una segunda pantalla para la cocina,
  en HTML/CSS/JS puro (sin frameworks), en negro con acentos rojos:
  cada pedido activo en su tarjeta, con cronómetro en vivo y el borde
  que pasa de neutro a amarillo a rojo pulsante mientras más espera
  (0–6 min / 6–12 min / 12+ min), sonido cuando llega uno nuevo, y un
  toque para avanzarlo de estado. Corre aparte (`python kds_server.py`,
  puerto 5050) y se abre en cualquier navegador — tablet vieja, monitor
  de segunda — leyendo la misma base de datos que el resto de la app.
- **Búsqueda por nombre o código** — en Nuevo Pedido, un solo campo:
  si es un código de barras exacto lo agrega directo, si el texto no
  calza con ningún código busca por nombre (uno solo → lo agrega,
  varios → los lista para elegir).
- **Control de stock opcional** — por producto: las alitas preparadas
  no necesitan stock, pero una gaseosa o una malteada sí se pueden
  rastrear (+/− unidades, se descuenta solo al vender, aviso de stock
  bajo en Inventario y en Inicio). El menú ya trae 6 sabores de gaseosa
  (Coca-Cola, Coca-Cola Zero, Sprite, Fanta, Manzana Postobón,
  Colombiana) con 24 unidades de arranque para que el inventario tenga
  algo real que mostrar desde el primer momento.
- **Enviar inventario por WhatsApp** — un botón en Inventario arma un
  reporte de texto con las existencias de cada producto rastreado
  (marcando en rojo los que están en stock bajo) y lo manda por
  WhatsApp al número que configures — así el conteo no se queda
  perdido en un papel, queda en el chat.
- **Propina sugerida** — botones de 10/15/20% que calculan la propina
  sobre el subtotal, en el cobro de mostrador y en el cobro de mesa.

## Modo Administrador / Empleado

La app abre en **modo Empleado** por defecto: mostrador, mesas y
pedidos, sin acceso a precios, reportes ni cuadre de caja. Desde el
botón al final de la barra lateral se entra a **modo Administrador**
con un PIN (`ADMIN_PIN` en tu `.env`, por defecto `1234` — cámbialo).
Volver a modo Empleado no pide PIN. Esto es un candado operativo para
evitar errores del día a día, no una capa de seguridad fuerte — cualquiera
con acceso al código puede leer el PIN en `.env`.

| | Empleado | Administrador |
|---|---|---|
| Nuevo pedido, Pedidos, Mesas (usar) | ✓ | ✓ |
| Cancelar / devolver un pedido | ✓ | ✓ |
| Cambiar un pedido de mesa | ✓ | ✓ |
| Simulador Rappi, WhatsApp IA | ✓ | ✓ |
| Crear/eliminar mesas, organizar por zona | — | ✓ |
| Inventario (precios, disponibilidad, stock) | — | ✓ |
| Reportes | — | ✓ |
| Cuadre de Caja | — | ✓ |

## Pantalla de Cocina (KDS) — versión de escritorio

Con `main.py` corriendo, en otra terminal:

```powershell
python webapp.py
```

Y abres `http://localhost:8080/cocina` en el navegador de esa pantalla
(el KDS vive dentro de `webapp.py` — no hace falta usar toda la app
web, solo esa ruta). Se actualiza sola cada 4 segundos.



## Instalación (Windows)

```powershell
# 1. Instala Python 3.11 o más nuevo desde python.org (marca "Add to PATH")

# 2. Abre PowerShell en la carpeta del proyecto y crea un entorno virtual
python -m venv .venv
.venv\Scripts\activate

# 3. Instala las dependencias
pip install -r requirements.txt

# 4. Corre la app (la primera vez crea alitas_mix.db con el menú cargado)
python main.py
```

## Configura tus claves

Copia `.env.example` a `.env` y llena lo que vayas a usar:

```powershell
copy .env.example .env
```

No necesitas llenar todo de una vez — cada integración funciona en modo
simulación/limitado hasta que le pongas su clave. `ADMIN_PIN` (versión
de escritorio) y `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`/
`ADMIN_EMAILS_INICIALES` (versión web) sí conviene configurarlos desde
el primer día — sin eso no puedes entrar. `WHATSAPP_NOTIFICACIONES_NUMERO`
es el número al que llega el reporte de inventario.

### 🤖 IA de WhatsApp (Claude)

1. Crea una clave en https://console.anthropic.com/settings/keys
2. Ponla en `.env` como `ANTHROPIC_API_KEY=sk-ant-...`
3. Pestaña **WhatsApp IA** dentro de la app → escribe un pedido de
   prueba. No necesitas nada más configurado para probar esto.

### 💬 WhatsApp de verdad (Cloud API de Meta)

El webhook que Meta necesita vive en `webapp.py` (ruta `/webhook`) —
así que aunque uses la app de escritorio para atender, este trozo corre
por webapp.py. Meta necesita poder enviarle mensajes a una URL pública:

1. Crea una cuenta de Meta Business y una WhatsApp Business Account en
   https://developers.facebook.com (Meta te guía paso a paso: número
   de prueba gratis para empezar, número real después).
2. Copia el token y el ID de número de teléfono a tu `.env`
   (`WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`).
3. Corre: `python webapp.py` (puerto 8080 por defecto)
4. Para probarlo desde tu computador (sin desplegarlo todavía a un
   servidor), expón el puerto con [ngrok](https://ngrok.com):
   `ngrok http 8080`
5. En la configuración de tu app de Meta, registra
   `https://xxxx.ngrok.app/webhook` como webhook, con el mismo
   `WHATSAPP_VERIFY_TOKEN` que pusiste en tu `.env`.
6. Cuando quede en producción, `webapp.py` debe correr en algo siempre
   encendido (un VPS pequeño, Railway, Render, etc.) — no en el mismo
   computador de la caja, que se apaga en la noche.

### 🛵 Rappi

Rappi no tiene una API pública de autoservicio: la integración real se
habilita cuando el restaurante ya está dado de alta como aliado y
Rappi entrega credenciales propias (o simplemente instala una tablet
en el local). Por eso `integrations/rappi_integration.py` trabaja así:

- **Ahora mismo**: pestaña "Simulador Rappi" → genera pedidos de
  ejemplo con tu menú real, para poder probar y hacer demos del flujo
  completo.
- **Cuando seas aliado oficial**: pon `RAPPI_MODO=api` y tus
  credenciales en `.env`, y adapta la función `_consultar_api_real()`
  al formato exacto que te entregue la documentación de Rappi para
  aliados (varía según el tipo de integración que te asignen).

### 🖨️ Impresora térmica (ESC/POS)

Funciona con la gran mayoría de impresoras térmicas de recibos
(Epson TM-T20/T88, Xprinter, genéricas POS-58/80). En `.env`:

```
IMPRESORA_TIPO=usb      # o "red" o "serial"
```

- **USB**: revisa el Vendor ID / Product ID en el Administrador de
  dispositivos de Windows y ajústalos en `config.py` (`IMPRESORA`).
- **Red**: pon la IP de la impresora en `IMPRESORA_IP`.
- **Sin impresora todavía**: deja `IMPRESORA_TIPO=ninguna` (por
  defecto) — la app sigue funcionando normal, solo que el ticket se
  muestra en la consola en vez de salir en papel.

## Empacarlo como .exe (para no depender de Python en la caja)

Con el proyecto funcionando, en Windows:

```powershell
pip install pyinstaller
pyinstaller --noconsole --onefile --name "AlitasMixPOS" main.py
```

El ejecutable queda en `dist\AlitasMixPOS.exe`. Cópialo junto con
`alitas_mix.db` (o déjalo crearla de nuevo) y tu `.env` a la carpeta
donde vaya a vivir en el computador del local.

## Estructura del proyecto

```
alitas_mix_pos/
├── webapp.py                     # 🌐 versión web: login Google, todas las páginas, KDS y webhook de WhatsApp
├── web_auth.py                   # login con Google — quién entra y con qué rol
├── templates/                    # páginas HTML de la versión web (Jinja2)
├── static/                       # CSS y JS de la versión web
├── main.py                       # 🖥️ versión de escritorio: ventana principal y modo admin/empleado
├── config.py                     # toda la configuración (lee .env) — la usan ambas versiones
├── database.py                   # SQLite: menú, mesas, pedidos, pagos, cuadre de caja, stock, usuarios
├── theme.py                      # colores (rojo y negro), tipografía, chips de salsa
├── kds/index.html                # Pantalla de Cocina — HTML+CSS+JS puro
├── integrations/
│   ├── printer_integration.py    # tickets/comandas ESC/POS
│   ├── rappi_integration.py      # simulador Rappi + API real (futuro)
│   ├── whatsapp_ai.py            # IA que interpreta y arma el pedido
│   └── whatsapp_notificaciones.py # envío saliente: respuestas a clientes + inventario
└── views/                        # las 9 pestañas de la versión de escritorio
```

## Ideas para seguir creciendo esto

- Reportes por rango de fechas y exportar a Excel (vi el botón en tu
  "Lista Facturas" de VectorPOS — quedó pendiente para la próxima)
- Turnos de caja con apertura además del cierre
- Dividir la cuenta de una mesa entre varios pagos
- Programar descuentos/promos por horario ("2x1 los martes")
- Multi-sucursal: mover `alitas_mix.db` a un servidor central (Postgres)
  para que varios locales compartan inventario y reportes
- Desplegar `webapp.py` en un servidor real (Railway, Render, un VPS)
  para que se pueda usar como SaaS de verdad, con un puente hacia la
  impresora del local (ver la sección de despliegue arriba)

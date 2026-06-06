# Sistema: Banco de Comercio Especializado

## Arquitectura

- **Backend**: Flask (Python) con aplicación en `app/`, punto de entrada `run.py`.
- **Base de datos**: SQLite (`biocomercio.db` en la raíz del proyecto) con tablas `users`, `catalog_products`, `transactions`, `tickets_soporte`.
- **Frontend**: `templates/index.html` con Tailwind CSS vía CDN; consume la API JSON bajo `/api/*`.
- **Estáticos**: imágenes en `static/img/` referenciadas con rutas `/static/...` y **carga perezosa** (`loading="lazy"`, `decoding="async"`).

### Flujo principal

1. El usuario navega los catálogos **A–G** (`GET /api/catalogos`, `GET /api/catalogo/<code>`).
2. Autenticación por **sesión** (`/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`). El registro pide nombre y apellido; **solo el correo es único** en base de datos. Acceso con **correo + contraseña**.
3. Compra simulada: `POST /api/checkout` valida método (`tarjeta` | `transferencia`), detalle de pago ficticio, total del carrito y **descuenta del saldo** del usuario insertando filas en `transactions`.
4. Soporte: `GET/POST /api/soporte/tickets` asociado al usuario autenticado.

## Seguridad

- **Contraseñas**: hash con **Bcrypt** (Flask-Bcrypt); no se almacenan contraseñas en claro.
- **Sesiones**: cookie de sesión firmada con `SECRET_KEY` (configurable por variable de entorno `BIOCOMERCIO_SECRET_KEY`).
- **Separación de datos sensibles**: el endpoint público de tendencias **no** expone saldos ni identidad; ver sección siguiente.

## Proxy de privacidad

El módulo `app/privacy_proxy.py` alimenta `GET /api/privacidad/mercados` (también enlazado en la UI como “Tendencias para cadenas”). Responde solo agregados:

- Ventas por `catalog_code` (conteos, montos totales, unidades).
- Número de **compradores distintos** (solo como entero agregado, sin listar usuarios).

**No** se incluyen: saldos bancarios, correos, nombre/apellido ni detalle de transacciones a nivel persona.

## Lógica de descuentos y asistente

- **Saldo inicial**: al registrarse, el usuario recibe **$5,000.00** simulados (`balance`).
- **Plan médico empático**: el asistente (`POST /api/asistente`) analiza el historial real en **Medicina (A)**. Si detecta patrón de **medicina suelta** (nombre con “suelto”/“fraccionad” o líneas con `unit_price` bajo umbral) o muchas compras acumuladas, activa o refuerza `medical_plan_discount` (hasta **12%** en catálogo A).
- **Aplicación en checkout**: para productos con `catalog_code = 'A'`, el precio unitario se reduce según `medical_plan_discount` antes de multiplicar por cantidad y descontar del saldo.

## API relevante (resumen)

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/catalogos` | Listado metadatos A–G |
| GET | `/api/catalogo/<A..G>` | Productos del catálogo |
| POST | `/api/auth/register` | Alta + sesión (correo único) |
| POST | `/api/auth/login` | Entrada con email + contraseña + sesión |
| POST | `/api/auth/logout` | Cierra sesión |
| GET | `/api/auth/me` | Estado y saldo (si hay sesión) |
| POST | `/api/checkout` | Pago simulado y movimientos |
| GET | `/api/transacciones/mias` | Historial del usuario |
| GET/POST | `/api/soporte/tickets` | Tickets de soporte |
| GET | `/api/privacidad/mercados` | Tendencias agregadas |
| POST | `/api/asistente` | Asistente invitado / miembro |

## Ejecución local

```bash
pip install -r requirements.txt
python run.py
```

Abrir `http://127.0.0.1:5000/`.

# 🌿 BioComercio — Plataforma de Comercio Especializado con Inteligencia de Compra

> Tienda virtual por catálogo con billetera virtual, sistema de descuentos por hábitos de compra, asistente de historial y capa de privacidad por diseño.

---

## 🚀 Demo rápida

```bash
git clone https://github.com/z4fkhiel/curso-web.git
cd curso-web/BioComercio-Oficial
pip install -r requirements.txt
python run.py
# → http://127.0.0.1:5000
```

---

## 📌 ¿Qué es BioComercio?

Plataforma de comercio por catálogo (7 categorías: Medicina, Higiene, Limpieza, Vehículos, Gaming, Móviles, Electrodomésticos) con cuatro capas de lógica propias:

1. **Billetera virtual** — cada usuario opera con saldo real en base de datos. El checkout valida fondos, aplica descuentos en precio unitario y ejecuta débito + registro de transacción de forma atómica con rollback ante cualquier fallo.
2. **Motor de descuentos** — evalúa el historial de compras y activa beneficios automáticamente según hábitos (consumo médico acumulado, fidelidad global, cross-selling entre catálogos).
3. **Asistente de historial** — responde en lenguaje natural: escribe una fecha `YYYY-MM-DD` y devuelve el desglose de compras de ese día con totales por producto.
4. **Proxy de privacidad** — expone tendencias de mercado de forma agregada, sin saldos ni identidad de usuario, separado por diseño en su propio módulo.

---

## 💳 Billetera virtual — lógica transaccional

Cada usuario registrado recibe **$5,000.00** de saldo inicial simulado. El flujo de pago implementa lógica transaccional real:

```
1. Validar método de pago (tarjeta | transferencia)
2. Calcular total aplicando descuentos en precio unitario (no como cupón al final)
3. Verificar saldo suficiente → error descriptivo si no alcanza
4. try:
     Descontar saldo del usuario (UPDATE)
     Insertar línea por producto en transactions (INSERT × n)
     commit()
   except:
     rollback()  ← ninguna operación parcial queda registrada
5. Retornar nuevo saldo al frontend
```

Esto garantiza que si falla cualquier inserción intermedia, el saldo **no** se descuenta y ninguna transacción queda en estado inconsistente.

---

## ✨ Funcionalidades principales

### 📊 Motor de descuentos por hábitos
| Regla | Disparador | Beneficio |
|-------|-----------|-----------|
| Plan Médico | Gasto acumulado > $80 en Cat. A | 12% OFF en Medicina |
| Fidelidad global | ≥ 3 compras realizadas | 5% descuento general |
| Cross-sell Tech→Gaming | Compró Cat. F sin Cat. E | 10% bono en primera consola |
| Exploración | Sin compras en Cat. D | Seguro bonificado en Vehículos |

> Los descuentos se aplican sobre el **precio unitario** antes de multiplicar por cantidad, no como ajuste posterior al total.

### 💬 Asistente de historial
- Detección de intenciones por análisis de texto (sin LLM externo — sin costo de API)
- Normalización de acentos para mayor tolerancia en las consultas
- Fecha exacta `YYYY-MM-DD` → desglose por producto con total del día
- Consulta de beneficios → análisis de descuentos activos y próximos a desbloquear
- Modo invitado y modo miembro con respuestas diferenciadas

### 🔒 Privacidad por diseño
- `privacy_proxy.py` expone solo datos agregados (ventas por catálogo, compradores únicos como entero)
- Sin saldos, sin emails, sin historial individual en la vista pública
- Contraseñas con Bcrypt — nunca en texto claro en ninguna capa

---

## 🛠️ Stack técnico

| Tecnología | Rol |
|------------|-----|
| Python 3 + Flask 3.0 | Backend, routing, sesiones |
| Flask-Bcrypt | Hash seguro de contraseñas |
| SQLite | Base de datos (usuarios, billetera, productos, transacciones, tickets) |
| Tailwind CSS (CDN) | Interfaz responsive |
| HTML / JavaScript (Vanilla) | Frontend sin framework adicional |

---

## 🏗️ Arquitectura

```
BioComercio-Oficial/
├── run.py                      # Punto de entrada (Flask factory)
├── requirements.txt
├── biocomercio.db              # Base de datos SQLite (auto-generada)
├── app/
│   ├── __init__.py             # create_app() — factory pattern
│   ├── routes.py               # Endpoints REST bajo /api/*
│   ├── database.py             # Conexión, init, seed y migraciones
│   ├── assistant_service.py    # Motor de intenciones y respuestas
│   └── privacy_proxy.py        # Capa de privacidad para vista de mercados
├── templates/
│   └── index.html              # UI completa con Tailwind
├── static/img/                 # Imágenes por catálogo
└── docs/
    ├── SISTEMA.md              # Documentación técnica y referencia de API
    └── PERSONALIDAD.md         # Guía de tono y ética del asistente
```

---

## 🔌 API REST

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/catalogos` | Lista de catálogos A–G |
| GET | `/api/catalogo/<code>` | Productos del catálogo |
| POST | `/api/auth/register` | Registro — crea billetera con $5,000 iniciales |
| POST | `/api/auth/login` | Login con email + contraseña |
| GET | `/api/auth/me` | Estado de sesión y saldo actual |
| POST | `/api/checkout` | Pago con validación de saldo, descuentos y commit atómico |
| GET | `/api/transacciones/mias` | Historial del usuario autenticado |
| GET/POST | `/api/soporte/tickets` | Sistema de tickets de soporte |
| GET | `/api/privacidad/mercados` | Tendencias agregadas (sin datos personales) |
| POST | `/api/asistente` | Asistente conversacional (invitado o miembro) |

---

## 🔐 Seguridad

- **Bcrypt** para almacenamiento de contraseñas
- **SECRET_KEY** configurable por variable de entorno `BIOCOMERCIO_SECRET_KEY`
- **Sesiones firmadas** con cookie de servidor
- **Separación de datos sensibles** — el endpoint público pasa obligatoriamente por el proxy de privacidad
- **Foreign keys activas** en SQLite (`PRAGMA foreign_keys = ON`)
- **`@login_required`** decorator en todos los endpoints que acceden a datos del usuario

---

## 💡 Decisiones técnicas destacadas

- **Factory pattern** (`create_app()`) — permite configuración por entorno y testing sin estado global
- **Migración automática de esquema** — detecta tablas con esquema antiguo y las migra en el primer arranque, sin scripts externos ni herramientas adicionales
- **Transacciones atómicas** en checkout — commit/rollback explícito para garantizar consistencia entre saldo y registros
- **Billetera desacoplada del método de pago** — el saldo virtual puede sustituirse por integración con **Stripe** (o cualquier pasarela) sin modificar la lógica de descuentos ni el historial de transacciones
- **Asistente sin LLM externo** — detección de intenciones por regex con normalización de acentos, cero costo operativo
- **Lazy loading de imágenes** — `loading="lazy"` en tarjetas de producto

---

## 📈 Mejoras planificadas

- [ ] Tests unitarios para motor de descuentos y lógica transaccional
- [ ] Integración con **Stripe** para procesamiento de pagos reales — la arquitectura de billetera y checkout está diseñada para admitir esta sustitución sin cambios estructurales
- [ ] Migración a PostgreSQL para producción
- [ ] Panel de administración para productos y reglas de descuento
- [ ] Mejora del asistente con NLP (spaCy)
- [ ] Webhooks para notificaciones de descuentos desbloqueados

---

## 👤 Autor

**z4fkhiel** — [GitHub](https://github.com/z4fkhiel)  
Desarrollador backend con enfoque en Python, lógica de negocio y privacidad de datos.

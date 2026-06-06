import re
import sqlite3
import random
from typing import Any

# --- 1. CAPA DE NORMALIZACIÓN Y UTILIDADES ---

def _normaliza(msg: str) -> str:
    """Limpia el texto: quita acentos y lo pone en minúsculas."""
    t = (msg or "").strip().lower()
    t = re.sub(r"[áàäâ]", "a", t)
    t = re.sub(r"[éèëê]", "e", t)
    t = re.sub(r"[íìïî]", "i", t)
    t = re.sub(r"[óòöô]", "o", t)
    t = re.sub(r"[úùüû]", "u", t)
    return t

def _w(m: str, patron: str) -> bool:
    """Busca raíces de palabras (regex) para detectar intenciones."""
    return re.search(patron, m, re.I) is not None

# --- 2. CAPA DE ACCESO A DATOS (SQL) ---

def _obtener_resumen_por_fechas(db: sqlite3.Connection, user_id: int) -> str:
    """Genera el menú de fechas y gastos totales."""
    db.row_factory = sqlite3.Row
    cur = db.cursor()
    cur.execute("""
        SELECT date(created_at) as fecha, SUM(amount) as total, COUNT(*) as cantidad
        FROM transactions WHERE user_id = ? AND status = 'completada'
        GROUP BY fecha ORDER BY fecha DESC LIMIT 5
    """, (user_id,))
    rows = cur.fetchall()
    if not rows: return "Aún no tienes registros de compras en nuestro nodo."
    
    res = "**📅 TUS JORNADAS DE GASTO:**\n\n"
    for r in rows:
        res += f"• **{r['fecha']}**: Invertiste **${r['total']:,.2f}** ({r['cantidad']} productos)\n"
    res += "\n👉 Escribe una **fecha exacta** (ej: 2023-10-28) para ver el desglose."
    return res

def _obtener_detalle_fecha(db: sqlite3.Connection, user_id: int, fecha_buscada: str) -> str:
    """Muestra producto por producto lo comprado en un día específico."""
    db.row_factory = sqlite3.Row
    cur = db.cursor()
    cur.execute("""
        SELECT product_name, amount, catalog_code 
        FROM transactions 
        WHERE user_id = ? AND date(created_at) = ? AND status = 'completada'
    """, (user_id, fecha_buscada))
    rows = cur.fetchall()
    if not rows: return f"No encontré movimientos para el día {fecha_buscada}."
    
    detalle = f"🔍 **DETALLE DEL {fecha_buscada}:**\n"
    total = 0
    for r in rows:
        detalle += f"• [{r['catalog_code']}] {r['product_name']}: ${r['amount']:,.2f}\n"
        total += r['amount']
    detalle += f"\n💰 **Gasto total del día:** ${total:,.2f}"
    return detalle

# --- 3. CAPA DE INTELIGENCIA COMERCIAL (ANÁLISIS DE DESCUENTOS) ---

def _analizar_descuentos_y_oportunidades(db: sqlite3.Connection, user_id: int) -> str:
    """Analiza los 7 catálogos y genera recomendaciones proactivas."""
    cur = db.cursor()
    # 1. Datos básicos
    cur.execute("SELECT COUNT(*) FROM transactions WHERE user_id = ? AND status = 'completada'", (user_id,))
    total_compras = cur.fetchone()[0] or 0
    
    # 2. Gasto por categoría
    cur.execute("""
        SELECT catalog_code, SUM(amount) as total, COUNT(*) as n 
        FROM transactions WHERE user_id = ? AND status = 'completada' 
        GROUP BY catalog_code
    """, (user_id,))
    gastos = {row[0]: {"total": row[1], "n": row[2]} for row in cur.fetchall()}

    reporte = "**🚀 TUS BENEFICIOS Y HOJA DE RUTA:**\n\n"
    
    # Lógica Salud (A) -> Plan Médico
    gasto_A = gastos.get('A', {"total": 0})["total"]
    if gasto_A > 80:
        reporte += "✅ **Salud Pro:** Por tu alto consumo en medicinas, tienes un **12% OFF** en Planes Médicos Premium.\n"
    elif 0 < gasto_A <= 80:
        reporte += f"💡 **Salud:** Te faltan ${80 - gasto_A:.0f} en compras de Cat. A para activar el descuento en Planes Médicos.\n"

    # Lógica Fidelidad Global
    if total_compras >= 3:
        reporte += "✅ **Fidelidad:** 5% de descuento global activo por ser Socio Frecuente.\n"
    else:
        reporte += f"📈 **Fidelidad:** Realiza {3 - total_compras} compra(s) más para activar el bono global.\n"

    # Lógica Cross-Selling (Ahorro cruzado)
    if 'F' in gastos and 'E' not in gastos:
        reporte += "🎮 **Gaming:** Como compraste tecnología (F), tu primera consola (E) tiene un **10% de bono**.\n"
    
    if 'D' not in gastos:
        reporte += "🚜 **Movilidad:** No has explorado el Catálogo D. Tu primer vehículo tiene seguro bonificado por el banco.\n"

    reporte += "\n*¿Deseas que te explique cómo aplicar alguno de estos?*"
    return reporte

# --- 4. MOTOR DE INTENCIONES Y RESPUESTAS ---

def _intenciones(m: str) -> set[str]:
    out = set()
    if not m.strip(): return {"vacio"}
    if re.search(r"\d{4}-\d{2}-\d{2}", m): return {"ver_fecha_especifica"}
    
    if _w(m, r"benefic|ventaj|porque|sirv|descuent|ahorr|ofert|ganar"): out.add("beneficios")
    if _w(m, r"sald|diner|balanc|cuant|teng|plat"): out.add("saldo")
    if _w(m, r"historial|compr|movimient|hic|gast|fech"): out.add("historial")
    if _w(m, r"medicin|salud|plan|doctor|hospital"): out.add("medicina")
    if _w(m, r"registr|unir|cuent|crear|login"): out.add("registro")
    if _w(m, r"ayuda|soporte|falla|error|ticket"): out.add("soporte")
    
    if not out: out.add("otro")
    return out

def _respuesta_invitado(m: str) -> str:
    ints = _intenciones(m)
    if "beneficios" in ints:
        return ("**¿Por qué BioComercio es diferente?**\n\n"
                "1. **Privacidad Blindada:** Tu saldo real es invisible para las tiendas.\n"
                "2. **IA de Ahorro:** Te avisamos cuando es más barato cambiar a un plan que comprar medicinas sueltas.\n"
                "3. **Bono Socios:** Al registrarte, inicias con **$5,000** virtuales.")
    if "registro" in ints:
        return "Haz clic en **'Registro'** arriba. Solo necesitas nombre y correo para activar tu nodo bancario seguro."
    return "Hola. Soy tu Asesor BioComercio. Puedo explicarte mis **beneficios**, ayudarte con el **registro** o hablarte de mis **7 catálogos**."

def responder_asistente(db: sqlite3.Connection, mensaje_usuario: str, user_id: int | None, nombre: str | None, apellido: str | None) -> dict[str, Any]:
    try:
        raw = (mensaje_usuario or "").strip()
        m = _normaliza(raw)
        nom = nombre or "socio"

        if user_id is None:
            return {"modo": "invitado", "respuesta": _respuesta_invitado(m)}

        # Carga de estado bancario
        cur = db.cursor()
        cur.execute("SELECT balance FROM users WHERE id = ?", (user_id,))
        balance = float(cur.fetchone()[0])
        
        ints = _intenciones(m)
        
        # 1. Prioridad: Detalle de Fecha
        if "ver_fecha_especifica" in ints:
            fecha = re.search(r"\d{4}-\d{2}-\d{2}", m).group()
            return {"modo": "miembro", "respuesta": _obtener_detalle_fecha(db, user_id, fecha)}

        # 2. Prioridad: Descuentos y Beneficios (Capa de Inteligencia)
        if "beneficios" in ints:
            return {"modo": "miembro", "respuesta": _analizar_descuentos_y_oportunidades(db, user_id)}

        # 3. Prioridad: Historial General
        if "historial" in ints:
            return {"modo": "miembro", "respuesta": _obtener_resumen_por_fechas(db, user_id)}

        # 4. Prioridad: Saldo y Privacidad
        if "saldo" in ints:
            return {"modo": "miembro", "respuesta": f"Tu saldo blindado es: **${balance:,.2f}**. Este dato no es compartido con las cadenas de mercado."}

        # 5. Soporte
        if "soporte" in ints:
            return {"modo": "miembro", "respuesta": "He activado el modo soporte. Si tienes un error con un pago, descríbelo y generaré un ticket #TK-" + str(random.randint(1000,9999)) + "."}

        # Fallback inteligente
        return {
            "modo": "miembro", 
            "respuesta": f"Hola {nom}, ¿deseas ver tus **descuentos actuales**, tu **historial por fechas** o consultar tu **saldo**?"
        }
    
    except Exception as e:
        return {"modo": "error", "respuesta": f"Nodo de IA fuera de línea. Detalle: {str(e)}"}
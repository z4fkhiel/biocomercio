"""
Capa de proxy de privacidad: expone tendencias agregadas para la cadena de mercados
sin saldos bancarios ni identificadores de usuario.
"""

from __future__ import annotations

import sqlite3
from typing import Any


def tendencias_para_mercados(db: sqlite3.Connection) -> dict[str, Any]:
    """
    Solo datos agregados: conteos y montos por catálogo, sin user_id ni balances.
    """
    cur = db.cursor()
    cur.execute(
        """
        SELECT
            catalog_code,
            COUNT(*) AS ventas_count,
            COALESCE(SUM(amount), 0) AS monto_total,
            COALESCE(SUM(quantity), 0) AS unidades
        FROM transactions
        WHERE status = 'completada'
        GROUP BY catalog_code
        ORDER BY catalog_code
        """
    )
    por_catalogo: dict[str, dict[str, float | int]] = {}
    for row in cur.fetchall():
        por_catalogo[row["catalog_code"]] = {
            "ventas_count": int(row["ventas_count"]),
            "monto_total": float(row["monto_total"]),
            "unidades": int(row["unidades"]),
        }
    cur.execute(
        """
        SELECT COUNT(DISTINCT user_id) AS compradores_unicos
        FROM transactions WHERE status = 'completada'
        """
    )
    compradores = int(cur.fetchone()["compradores_unicos"] or 0)
    return {
        "nivel_privacidad": "agregado_sin_saldos_ni_pii",
        "por_catalogo": por_catalogo,
        "compradores_unicos_totales": compradores,
        "nota": "No se exponen saldos de cuenta ni datos personales.",
    }

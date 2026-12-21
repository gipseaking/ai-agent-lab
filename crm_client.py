import os
from typing import Any

import psycopg
from psycopg.rows import dict_row


class CRMClient:
    """Клиент для доступа к каталогу товаров (PostgreSQL)."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    async def get_product_price(self, sku: str) -> dict[str, Any]:
        """Returns the exact name, price, stock, and category for a product by its SKU."""
        sku = sku.strip()
        async with await psycopg.AsyncConnection.connect(
            self.dsn, row_factory=dict_row
        ) as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT sku, name, price, stock, category
                    FROM products
                    WHERE UPPER(sku) = UPPER(%s);
                    """,
                    (sku,),
                )
                row = await cur.fetchone()

        if row:
            return {"found": True, **row}

        return {"found": False, "sku": sku, "error": "Product not found"}

    async def search_products(
        self, query: str | None = None, category: str | None = None
    ) -> dict[str, Any]:
        """Searches products by optional name/SKU (typo-tolerant via pg_trgm) and optional category."""
        q = query.strip() if query else None
        conditions: list[str] = []
        sql_params: list[Any] = []

        if q:
            score_expr = "GREATEST(word_similarity(%s, name), word_similarity(%s, sku))"
            sql_params.extend([q, q])
            conditions.append(
                "(name ILIKE %s OR sku ILIKE %s OR %s <%% name OR %s <%% sku)"
            )
            sql_params.extend([f"%{q}%", f"%{q}%", q, q])
        else:
            score_expr = "0"

        if category:
            conditions.append("LOWER(category) = LOWER(%s)")
            sql_params.append(category.strip())

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        sql = f"""
            SELECT sku, name, price, stock, category,
                   {score_expr} AS score
            FROM products
            {where_clause}
            ORDER BY score DESC, sku ASC
            LIMIT 10;
        """

        async with await psycopg.AsyncConnection.connect(
            self.dsn, row_factory=dict_row
        ) as conn:
            async with conn.cursor() as cur:
                if q:
                    await cur.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.2;")
                await cur.execute(sql, sql_params)
                rows = await cur.fetchall()

        results = [{k: v for k, v in r.items() if k != "score"} for r in rows]
        return {"found": len(results) > 0, "count": len(results), "products": results}
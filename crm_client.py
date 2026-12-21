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
        self, query: str, category: str | None = None
    ) -> dict[str, Any]:
        """Searches products by name, SKU (typo-tolerant via pg_trgm), and optional category."""
        q = query.strip()

        sql = """
            SELECT sku, name, price, stock, category,
                   GREATEST(word_similarity(%s, name), word_similarity(%s, sku)) AS score
            FROM products
            WHERE (
                name ILIKE %s
                OR sku ILIKE %s
                OR %s <%% name
                OR %s <%% sku
            )
        """
        sql_params: list[Any] = [q, q, f"%{q}%", f"%{q}%", q, q]

        if category:
            sql += " AND LOWER(category) = LOWER(%s)"
            sql_params.append(category.strip())

        sql += " ORDER BY score DESC, sku ASC LIMIT 10;"

        async with await psycopg.AsyncConnection.connect(
            self.dsn, row_factory=dict_row
        ) as conn:
            async with conn.cursor() as cur:
                await cur.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.2;")
                await cur.execute(sql, sql_params)
                rows = await cur.fetchall()

        results = [{k: v for k, v in r.items() if k != "score"} for r in rows]
        return {"found": len(results) > 0, "count": len(results), "products": results}
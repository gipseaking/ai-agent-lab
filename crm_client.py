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

    async def create_order(
        self, sku: str, quantity: int, customer_name: str
    ) -> dict[str, Any]:
        """Atomically reserves stock and creates an order inside a DB transaction."""
        normalized_sku = sku.strip().upper()
        name = customer_name.strip()

        async with await psycopg.AsyncConnection.connect(
            self.dsn, row_factory=dict_row
        ) as conn:
            async with conn.transaction():
                async with conn.cursor() as cur:
                    # 1. Атомарно проверяем и списываем остаток
                    await cur.execute(
                        """
                        UPDATE products
                        SET stock = stock - %s
                        WHERE UPPER(sku) = %s AND stock >= %s
                        RETURNING sku, name, price, stock;
                        """,
                        (quantity, normalized_sku, quantity),
                    )
                    product = await cur.fetchone()

                    if not product:
                        # Проверяем, нет ли товара вообще или просто не хватает остатка
                        await cur.execute(
                            "SELECT sku, name, stock FROM products WHERE UPPER(sku) = %s;",
                            (normalized_sku,),
                        )
                        existing = await cur.fetchone()
                        if not existing:
                            return {
                                "success": False,
                                "error": f"Product with SKU '{sku}' not found.",
                            }
                        return {
                            "success": False,
                            "error": (
                                f"Not enough stock for {existing['name']} ({existing['sku']}). "
                                f"Requested: {quantity}, available: {existing['stock']}."
                            ),
                        }

                    # 2. Создаём запись в таблице orders
                    total_price = product["price"] * quantity
                    await cur.execute(
                        """
                        INSERT INTO orders (sku, quantity, customer_name, total_price, status)
                        VALUES (%s, %s, %s, %s, 'reserved')
                        RETURNING id, status, created_at;
                        """,
                        (product["sku"], quantity, name, total_price),
                    )
                    order = await cur.fetchone()

        return {
            "success": True,
            "order_id": order["id"],
            "status": order["status"],
            "sku": product["sku"],
            "product_name": product["name"],
            "quantity": quantity,
            "total_price": total_price,
            "remaining_stock": product["stock"],
            "customer_name": name,
        }
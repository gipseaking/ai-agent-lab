import os
import psycopg

DSN = os.getenv("DATABASE_URL")
if not DSN:
    raise RuntimeError("DATABASE_URL is not set")

def init_db() -> None:
    with psycopg.connect(DSN) as conn:
        with conn.cursor() as cur:
            # Сразу включаем расширение для нечёткого поиска по опечаткам
            cur.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

            cur.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    sku TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    price INTEGER NOT NULL,
                    stock INTEGER NOT NULL,
                    category TEXT NOT NULL
                );
            """)
            
            cur.execute("""
               CREATE TABLE IF NOT EXISTS orders (
                    id SERIAL PRIMARY KEY,
                    sku VARCHAR(50) NOT NULL REFERENCES products(sku),
                    quantity INT NOT NULL CHECK (quantity > 0),
                    customer_name VARCHAR(100) NOT NULL,
                    total_price INT NOT NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'reserved',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # GIN-индекс по sku и name для быстрого поиска с опечатками
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_products_sku_trgm
                ON products USING gin (sku gin_trgm_ops);
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_products_name_trgm
                ON products USING gin (name gin_trgm_ops);
            """)

            products = [
                ("A-100", "Nike Air Max", 12000, 4, "shoes"),
                ("B-205", "Adidas Gazelle", 9500, 0, "shoes"),
                ("C-310", "New Balance 574", 11200, 7, "shoes"),
                ("D-404", "Puma Suede Classic", 8900, 2, "shoes"),
                ("E-501", "Nike Running Hoodie", 6500, 12, "apparel"),
            ]

            # В psycopg параметры передаются через %s (вместо ? в sqlite3)
            cur.executemany("""
                INSERT INTO products (sku, name, price, stock, category)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (sku) DO UPDATE SET
                    name = EXCLUDED.name,
                    price = EXCLUDED.price,
                    stock = EXCLUDED.stock,
                    category = EXCLUDED.category;
            """, products)

    print("PostgreSQL: таблица products, pg_trgm и данные готовы!")

if __name__ == "__main__":
    init_db()
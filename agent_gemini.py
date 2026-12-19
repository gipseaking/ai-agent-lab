import json
import psycopg
import openai
from psycopg.rows import dict_row

import os
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GEMINI_API_KEY"),
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    max_retries=5,
)    
MODEL = "gemini-3.5-flash-lite"
MAX_STEPS = 5
DSN = "postgresql://agent:agent_password@localhost:5432/store_db"


class ProductPriceInput(BaseModel):
    sku: str = Field(
        ...,
        min_length=3,
        max_length=20,
        description="Артикул товара в формате вроде A-100 или B-205",
    )

class SearchProductsInput(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Часть названия товара или бренд для поиска (например: 'Nike', 'Gazelle', 'hoodie')",
    )
    category: str | None = Field(
        default=None,
        description="Необязательный фильтр по категории: 'shoes' или 'apparel'",
    )

def get_product_price(params: ProductPriceInput) -> dict:
    """Возвращает точную цену и остаток товара по его артикулу (SKU)."""
    sku = params.sku.strip()
    with psycopg.connect(DSN, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sku, name, price, stock, category
                FROM products
                WHERE UPPER(sku) = UPPER(%s);
                """,
                (sku,),
            )
            row = cur.fetchone()

    if row:
        return {"found": True, **row}

    return {"found": False, "sku": sku, "error": "Товар не найден"}

def search_products(params: SearchProductsInput) -> dict:
    """
    Ищет товары по названию, артикулу (включая опечатки) и опциональной категории.
    ВАЖНО: уже возвращает актуальные price и stock для каждого найденного товара.
    Если товар найден здесь, НЕ вызывай get_product_price повторно.
    """
    q = params.query.strip()
    category = params.category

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
    sql_params: list = [q, q, f"%{q}%", f"%{q}%", q, q]

    if category:
        sql += " AND LOWER(category) = LOWER(%s)"
        sql_params.append(category.strip())

    sql += " ORDER BY score DESC, sku ASC LIMIT 10;"

    with psycopg.connect(DSN, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.2;")
            cur.execute(sql, sql_params)
            rows = cur.fetchall()

    results = [{k: v for k, v in r.items() if k != "score"} for r in rows]
    return {"found": len(results) > 0, "count": len(results), "products": results}


TOOLS_REGISTRY = {
    "get_product_price": (ProductPriceInput, get_product_price),
    "search_products": (SearchProductsInput, search_products),
}

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_product_price",
            "description": "Возвращает название, цену и остаток товара на складе по артикулу (sku).",
            "parameters": ProductPriceInput.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": "Поиск товаров в каталоге по названию, бренду или категории, если точный артикул (SKU) неизвестен. Возвращает артикулы, актуальные цены и остатки. Если данные уже получены через этот поиск, НЕ вызывай get_product_price повторно.",
            "parameters": SearchProductsInput.model_json_schema(),
        },
    },
]


def run_agent(user_message: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "Ты — ассистент магазина. Отвечай кратко и по делу. "
                "Никогда не придумывай цены и наличие — всегда проверяй через get_product_price."
            ),
        },
        {"role": "user", "content": user_message},
    ]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n--- Шаг цикла {step} ---")

        try:
            response = client.chat.completions.create(
                model=MODEL,  
                messages=messages,
                tools=TOOLS_SCHEMA,
            )
        except openai.APIStatusError as e:
            print(f"\n[Ошибка API] HTTP {e.status_code}")
            print(f"Тело ответа: {e.response.text}\n")
            raise
        except Exception as e:
            print(f"\n[Неожиданная ошибка] {type(e).__name__}: {e}\n")
            raise

        msg = response.choices[0].message

        if not msg.tool_calls:
            return msg.content or ""

        messages.append(msg)

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            fn_args = json.loads(tool_call.function.arguments or "{}")
            print(f"[LLM -> Тул] {fn_name}({fn_args})")

            if fn_name not in TOOLS_REGISTRY:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": f"Инструмент '{fn_name}' не существует.",
                })
                continue

            schema_cls, handler = TOOLS_REGISTRY[fn_name]
            try:
                validated_args = schema_cls(**fn_args)
                result = handler(validated_args)
                print(f"[Тул -> LLM] {result}")
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })
            except ValidationError as e:
                print(f"[ValidationError] {e}")
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": f"Ошибка валидации аргументов: {e}. Исправь и попробуй снова.",
                })

    return "Превышен лимит шагов агента (MAX_STEPS)."


if __name__ == "__main__":
    reply = run_agent("что есть из найк")
    print("\n=== ОТВЕТ ПОЛЬЗОВАТЕЛЮ ===")
    print(reply)
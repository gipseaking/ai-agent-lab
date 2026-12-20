import asyncio
import json
import os
import openai
import psycopg
from dotenv import load_dotenv
from openai import AsyncOpenAI
from psycopg.rows import dict_row
from pydantic import BaseModel, Field, ValidationError

load_dotenv()

client = AsyncOpenAI(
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
        description="Product SKU in a format like A-100 or B-205.",
    )


class SearchProductsInput(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Partial product name, brand, or SKU to search for (e.g., 'Nike', 'Gazelle', 'hoodie').",
    )
    category: str | None = Field(
        default=None,
        description="Optional category filter: 'shoes' or 'apparel'.",
    )


async def get_product_price(params: ProductPriceInput) -> dict:
    """Returns the exact name, price, stock, and category for a product by its SKU."""
    sku = params.sku.strip()
    async with await psycopg.AsyncConnection.connect(DSN, row_factory=dict_row) as conn:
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


async def search_products(params: SearchProductsInput) -> dict:
    """
    Searches products by name, SKU (including typos), and an optional category.
    IMPORTANT: already returns current price and stock for every matched product.
    If a product is found here, do NOT call get_product_price again.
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

    async with await psycopg.AsyncConnection.connect(DSN, row_factory=dict_row) as conn:
        async with conn.cursor() as cur:
            await cur.execute("SET LOCAL pg_trgm.word_similarity_threshold = 0.2;")
            await cur.execute(sql, sql_params)
            rows = await cur.fetchall()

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
            "description": "Returns the product name, price, and current stock level by exact SKU.",
            "parameters": ProductPriceInput.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Searches the product catalog by name, brand, SKU (typo-tolerant), or category "
                "when the exact SKU is unknown. Returns SKUs, current prices, and stock levels. "
                "Do NOT call get_product_price again if the product data is already returned here."
            ),
            "parameters": SearchProductsInput.model_json_schema(),
        },
    },
]


async def run_agent(user_message: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a store assistant. Keep your answers concise and helpful. "
                "Never invent prices or availability — always verify them using the available tools "
                "(use search_products for browsing/fuzzy search, or get_product_price when given an exact SKU)."
            ),
        },
        {"role": "user", "content": user_message},
    ]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n--- Step {step} ---")

        try:
            response = await client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOLS_SCHEMA,
            )
        except openai.APIStatusError as e:
            print(f"\n[API Error] HTTP {e.status_code}")
            print(f"Response body: {e.response.text}\n")
            raise
        except Exception as e:
            print(f"\n[Unexpected Error] {type(e).__name__}: {e}\n")
            raise

        msg = response.choices[0].message

        if not msg.tool_calls:
            return msg.content or ""

        messages.append(msg)

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            fn_args = json.loads(tool_call.function.arguments or "{}")
            print(f"[LLM -> Tool] {fn_name}({fn_args})")

            if fn_name not in TOOLS_REGISTRY:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": f"Tool '{fn_name}' does not exist.",
                })
                continue

            schema_cls, handler = TOOLS_REGISTRY[fn_name]
            try:
                validated_args = schema_cls(**fn_args)
                result = await handler(validated_args)
                print(f"[Tool -> LLM] {result}")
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
                    "content": f"Argument validation error: {e}. Please fix and try again.",
                })

    return "Agent step limit exceeded (MAX_STEPS)."


if __name__ == "__main__":
    reply = asyncio.run(run_agent("What Nike items do you have?"))
    # reply = asyncio.run(run_agent("что есть из найк"))
    print("\n=== USER REPLY ===")
    print(reply)
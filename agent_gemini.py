import asyncio
import json
import os
import inspect
import openai
from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError
from typing import Any, Literal
from crm_client import CRMClient

load_dotenv()

client = AsyncOpenAI(
    api_key=os.getenv("GEMINI_API_KEY"),
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    max_retries=5,
)
crm = CRMClient(dsn=os.environ["DATABASE_URL"])

MODEL = "gemini-3.5-flash-lite"
MAX_STEPS = 5


class ProductPriceInput(BaseModel):
    sku: str = Field(
        ...,
        min_length=3,
        max_length=20,
        description="Product SKU in a format like A-100 or B-205.",
    )


class SearchProductsInput(BaseModel):
    query: str | None = Field(
        default=None,
        min_length=2,
        max_length=50,
        description=(
            "Optional partial product name, brand, or SKU to search for (e.g., 'Nike', 'Gazelle', 'hoodie'). "
            "Translate non-English search terms to English before calling. "
            "Leave null when browsing an entire category. "
            "Do NOT put category names like 'apparel' or 'shoes' here — use the 'category' parameter."
        ),
    )
    category: Literal["shoes", "apparel"] | None = Field(
        default=None,
        description=(
            "Optional category filter. Use 'shoes' for footwear or 'apparel' for clothing "
            "(e.g., hoodies, t-shirts, jackets). Leave null if the user didn't specify a category."
        ),
    )

class CreateOrderInput(BaseModel):
    sku: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Exact product SKU to order (e.g., 'E-501'). Look up the SKU via search_products first if unknown.",
    )
    quantity: int = Field(
        ...,
        gt=0,
        le=100,
        description="Number of units to reserve/order (must be at least 1).",
    )
    customer_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Customer name for the order reservation.",
    )


async def get_product_price(params: ProductPriceInput) -> dict[str, Any]:
    """Returns the exact name, price, stock, and category for a product by its SKU."""
    return await crm.get_product_price(params.sku)


async def search_products(params: SearchProductsInput) -> dict[str, Any]:
    """
    Searches products by name, SKU (including typos), and an optional category.
    IMPORTANT: already returns current price and stock for every matched product.
    If a product is found here, do NOT call get_product_price again.
    """
    return await crm.search_products(query=params.query, category=params.category)

async def create_order(params: CreateOrderInput) -> dict[str, Any]:
    """Creates a product reservation/order, checking and decrementing stock atomically."""
    return await crm.create_order(
        sku=params.sku,
        quantity=params.quantity,
        customer_name=params.customer_name,
    )

TOOLS_REGISTRY = {
    "get_product_price": (ProductPriceInput, get_product_price),
    "search_products": (SearchProductsInput, search_products),
    "create_order": (CreateOrderInput, create_order),
}

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": inspect.getdoc(handler) or "",
            "parameters": schema_cls.model_json_schema(),
        },
    }
    for name, (schema_cls, handler) in TOOLS_REGISTRY.items()
]

SYSTEM_PROMPT = (
    "You are a helpful e-commerce sales assistant for an apparel and footwear store. "
    "Use the available tools to check prices, search products, and create order reservations. "
    "Always look up a product's exact SKU via search_products before calling create_order "
    "if the SKU is not already known from the conversation. "
    "Never invent prices, stock counts, or SKUs. Respond clearly in the user's language."
)

SESSIONS: dict[str, list[dict[str, Any]]] = {}

async def run_agent(user_message: str, session_id: str) -> str:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = [
            {"role": "system", "content": SYSTEM_PROMPT},
        ]

    messages = SESSIONS[session_id]
    messages.append({"role": "user", "content": user_message})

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
    reply = asyncio.run(run_agent(user_message="What Nike items do you have?", session_id="test_session"))
    print("\n=== USER REPLY ===")
    print(reply)
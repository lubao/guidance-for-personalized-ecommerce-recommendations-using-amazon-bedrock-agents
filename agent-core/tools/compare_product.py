"""Product comparison tool with user-history enrichment and LLM summary.

Ported from lambda/handler.py compare_product() to use the Strands @tool
decorator with the shared agent-core helpers.
"""

import json
import logging

from strands import tool

from config import Config
from tools.helpers import (
    call_bedrock_llm,
    create_opensearch_client,
    get_embedding_for_text,
    get_item_info,
    get_user_info,
)

logger = logging.getLogger(__name__)

config = Config.load()


def _search(condition: str) -> list[dict] | str:
    """Vector search for products matching *condition* (mirrors search_product)."""
    embedding = get_embedding_for_text(condition)
    if isinstance(embedding, str):
        return embedding
    client = create_opensearch_client(config)
    if isinstance(client, str):
        return client
    query = {
        "size": 3,
        "query": {"knn": {"multimodal_vector": {"vector": embedding, "k": 3}}},
        "_source": ["item_id", "price", "style", "image_product_description"],
    }
    response = client.search(body=query, index="product-search-multimodal-index")
    return [
        {
            "item_id": h["_source"]["item_id"],
            "price": h["_source"]["price"],
            "style": h["_source"]["style"],
            "description": h["_source"]["image_product_description"],
        }
        for h in response["hits"]["hits"]
    ]


@tool
def compare_product(user_id: str, condition: str, preference: str) -> str:
    """Compare products for a user based on a search condition and their preferences.

    Args:
        user_id: The unique user identifier.
        condition: Text description of the products to compare.
        preference: The user's stated preferences to tailor the comparison.

    Returns:
        JSON string with 'items' (matching products) and 'summarize' (LLM comparison).
    """
    try:
        items = _search(condition)
        if isinstance(items, str):
            return items

        user = get_user_info(user_id, config)
        if isinstance(user, str):
            return user

        def _infos(ids: list) -> list[dict]:
            return [
                info
                for item_id in ids
                if isinstance(info := get_item_info(item_id, config), dict)
            ]

        prompt = (
            "You are a sales assistant tasked with recommending products. Consider the following\n"
            "<rules>\n"
            "1. Recommend lower-priced items.\n"
            f"2. Take user age {user['age']}, gender {user['gender']} into account.\n"
            f"3. Reflect on historical visit product: {_infos(user.get('visted', []))}.\n"
            f"4. Reflect on historical add-to-cart actions: {_infos(user.get('add_to_cart', []))}.\n"
            f"5. Reflect on historical purchases: {_infos(user.get('purchased', []))}.\n"
            f"6. Take user preferences into account: {preference}.\n"
            f"7. Available items: {items}.\n"
            "8. Output the recommended item in JSON format, preserving the original format.\n"
            "9. Sort by score in item.\n"
            "</rules>"
        )

        return json.dumps({"items": items, "summarize": call_bedrock_llm(prompt, config)})
    except Exception as exc:
        logger.error("Error comparing products: %s", exc)
        return f"Error comparing products: {exc}"

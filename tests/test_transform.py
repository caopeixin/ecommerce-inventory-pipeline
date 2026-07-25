from pathlib import Path
import pandas as pd

from ecommerce_pipeline.transform import combine_orders, load_name_mapping, normalise_shopify_orders


DATA = Path(__file__).parents[1] / "data" / "sample"


def test_product_name_mapping_is_applied() -> None:
    mapping = load_name_mapping(DATA / "product_name_mapping.csv")
    orders = normalise_shopify_orders(DATA / "shopify_orders.csv", mapping)
    assert "Aster Pushchair - Black" in set(orders["product_key"])
    assert "Starter Pushchair - Black" not in set(orders["product_key"])


def test_refunded_order_is_removed() -> None:
    mapping = load_name_mapping(DATA / "product_name_mapping.csv")
    orders = normalise_shopify_orders(DATA / "shopify_orders.csv", mapping)
    assert "S-1004" not in set(orders["order_id"])


def test_combine_orders_is_idempotent() -> None:
    mapping = load_name_mapping(DATA / "product_name_mapping.csv")
    incoming = normalise_shopify_orders(DATA / "shopify_orders.csv", mapping)
    combined = combine_orders(incoming, history=incoming.copy())
    assert len(combined) == len(incoming)
    assert combined["order_line_key"].is_unique

import pandas as pd

from ecommerce_pipeline.inventory import apply_inventory_updates


def test_bundle_deducts_each_component_and_is_not_reapplied() -> None:
    orders = pd.DataFrame([
        {
            "order_line_key": "shopify:S-1:0",
            "product_id": "shopify:BUNDLE",
            "quantity": 2,
            "inventory_updated": False,
        }
    ])
    mapping = pd.DataFrame([
        {"product_id": "shopify:BUNDLE", "component_id": "BOWL", "units_per_sale": 1},
        {"product_id": "shopify:BUNDLE", "component_id": "SPOON", "units_per_sale": 1},
    ])
    inventory = pd.DataFrame([
        {"component_id": "BOWL", "component_name": "Bowl", "stock_qty": 10, "unit_cost": 8.0},
        {"component_id": "SPOON", "component_name": "Spoon", "stock_qty": 10, "unit_cost": 3.5},
    ])

    updated_orders, updated_inventory, exceptions = apply_inventory_updates(orders, mapping, inventory)
    assert exceptions.empty
    assert updated_orders.loc[0, "inventory_updated"]
    assert dict(zip(updated_inventory["component_id"], updated_inventory["stock_qty"])) == {"BOWL": 8, "SPOON": 8}

    _, second_inventory, _ = apply_inventory_updates(updated_orders, mapping, updated_inventory)
    assert dict(zip(second_inventory["component_id"], second_inventory["stock_qty"])) == {"BOWL": 8, "SPOON": 8}

import pandas as pd

from ecommerce_pipeline.reporting import profitability_summary


def test_profitability_summary_uses_component_costs() -> None:
    orders = pd.DataFrame([
        {"platform": "shopify", "order_id": "1", "product_id": "P1", "quantity": 2, "order_total": 50.0}
    ])
    mapping = pd.DataFrame([
        {"product_id": "P1", "component_id": "C1", "units_per_sale": 1}
    ])
    inventory = pd.DataFrame([
        {"component_id": "C1", "unit_cost": 10.0}
    ])
    result = profitability_summary(orders, mapping, inventory, shipping_cost_per_order=5.0)
    assert result.loc[0, "estimated_product_cost"] == 20.0
    assert result.loc[0, "estimated_profit"] == 25.0

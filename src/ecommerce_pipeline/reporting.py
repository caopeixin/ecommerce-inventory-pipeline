from __future__ import annotations

import pandas as pd

from .validation import require_columns


def monthly_sales_summary(orders: pd.DataFrame) -> pd.DataFrame:
    require_columns(orders, ["date", "platform", "order_id", "quantity", "order_total"], "orders")
    data = orders.copy()
    data["date"] = pd.to_datetime(data["date"], utc=True, errors="coerce")
    data["month"] = data["date"].dt.tz_localize(None).dt.to_period("M").astype(str)
    units = data.groupby(["month", "platform"], as_index=False)["quantity"].sum().rename(columns={"quantity": "units_sold"})
    order_counts = data.groupby(["month", "platform"], as_index=False)["order_id"].nunique().rename(columns={"order_id": "orders"})
    revenue = (
        data.drop_duplicates(["platform", "order_id"])
        .groupby(["month", "platform"], as_index=False)["order_total"]
        .sum()
        .rename(columns={"order_total": "net_order_value"})
    )
    result = units.merge(order_counts, on=["month", "platform"]).merge(revenue, on=["month", "platform"])
    result["net_order_value"] = result["net_order_value"].round(2)
    return result.sort_values(["month", "platform"]).reset_index(drop=True)


def unfulfilled_orders(orders: pd.DataFrame) -> pd.DataFrame:
    require_columns(
        orders,
        ["platform", "order_id", "fulfillment_status", "shipping_name", "shipping_street", "shipping_city", "shipping_postcode"],
        "orders",
    )
    unfulfilled_values = {"unfulfilled", "300"}
    status = orders["fulfillment_status"].astype(str).str.lower()
    columns = [
        "platform", "order_id", "shipping_name", "shipping_street", "shipping_city", "shipping_postcode"
    ]
    return orders.loc[status.isin(unfulfilled_values), columns].drop_duplicates(["platform", "order_id"])


def profitability_summary(
    orders: pd.DataFrame,
    component_mapping: pd.DataFrame,
    inventory: pd.DataFrame,
    shipping_cost_per_order: float = 8.0,
) -> pd.DataFrame:
    require_columns(orders, ["platform", "order_id", "product_id", "quantity", "order_total"], "orders")
    require_columns(component_mapping, ["product_id", "component_id", "units_per_sale"], "component mapping")
    require_columns(inventory, ["component_id", "unit_cost"], "inventory")

    product_costs = component_mapping.merge(
        inventory[["component_id", "unit_cost"]], on="component_id", how="left", validate="many_to_one"
    )
    product_costs["component_cost_per_sale"] = (
        product_costs["units_per_sale"] * product_costs["unit_cost"]
    )
    product_costs = (
        product_costs.groupby("product_id", as_index=False)["component_cost_per_sale"]
        .sum()
        .rename(columns={"component_cost_per_sale": "product_cost_per_sale"})
    )

    lines = orders.merge(product_costs, on="product_id", how="left")
    lines["line_product_cost"] = (
        lines["quantity"] * lines["product_cost_per_sale"].fillna(0)
    )
    order_count = lines[["platform", "order_id"]].drop_duplicates().shape[0]
    net_order_value = lines.drop_duplicates(["platform", "order_id"])["order_total"].sum()
    product_cost = lines["line_product_cost"].sum()
    shipping_cost = order_count * shipping_cost_per_order
    estimated_profit = net_order_value - product_cost - shipping_cost
    return pd.DataFrame([{
        "orders": order_count,
        "net_order_value": round(float(net_order_value), 2),
        "estimated_product_cost": round(float(product_cost), 2),
        "estimated_shipping_cost": round(float(shipping_cost), 2),
        "estimated_profit": round(float(estimated_profit), 2),
    }])

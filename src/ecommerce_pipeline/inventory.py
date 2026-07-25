from __future__ import annotations

from datetime import datetime, timezone
import pandas as pd

from .validation import require_columns


def apply_inventory_updates(
    orders: pd.DataFrame,
    component_mapping: pd.DataFrame,
    inventory: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    require_columns(orders, ["order_line_key", "product_id", "quantity", "inventory_updated"], "orders")
    require_columns(component_mapping, ["product_id", "component_id", "units_per_sale"], "component mapping")
    require_columns(inventory, ["component_id", "component_name", "stock_qty", "unit_cost"], "inventory")

    updated_orders = orders.copy()
    updated_inventory = inventory.copy()
    exceptions: list[dict[str, object]] = []
    stock_index = updated_inventory.set_index("component_id")["stock_qty"].to_dict()
    mapping_groups = {
        product_id: group[["component_id", "units_per_sale"]].to_dict("records")
        for product_id, group in component_mapping.groupby("product_id")
    }

    pending = updated_orders[~updated_orders["inventory_updated"].fillna(False)].copy()
    for index, row in pending.iterrows():
        product_id = row["product_id"]
        quantity = int(row["quantity"])
        if pd.isna(product_id) or product_id not in mapping_groups:
            exceptions.append({
                "order_line_key": row["order_line_key"],
                "product_id": product_id,
                "reason": "No component mapping",
            })
            continue
        if quantity <= 0:
            exceptions.append({
                "order_line_key": row["order_line_key"],
                "product_id": product_id,
                "reason": "Invalid quantity",
            })
            continue

        line_changes: list[tuple[str, int]] = []
        mapping_valid = True
        for item in mapping_groups[product_id]:
            component_id = item["component_id"]
            units = int(item["units_per_sale"]) * quantity
            if component_id not in stock_index:
                exceptions.append({
                    "order_line_key": row["order_line_key"],
                    "product_id": product_id,
                    "reason": f"Component not found: {component_id}",
                })
                mapping_valid = False
                break
            line_changes.append((component_id, units))
        if not mapping_valid:
            continue

        for component_id, units in line_changes:
            stock_index[component_id] -= units
        updated_orders.at[index, "inventory_updated"] = True

    updated_inventory["stock_qty"] = updated_inventory["component_id"].map(stock_index).astype(int)
    updated_inventory["updated_at"] = datetime.now(timezone.utc).isoformat()
    return updated_orders, updated_inventory, pd.DataFrame(exceptions)


def build_replenishment_report(
    orders: pd.DataFrame,
    component_mapping: pd.DataFrame,
    inventory: pd.DataFrame,
    lookback_days: int = 90,
    as_of: pd.Timestamp | None = None,
) -> pd.DataFrame:
    require_columns(orders, ["date", "product_id", "quantity"], "orders")
    require_columns(component_mapping, ["product_id", "component_id", "units_per_sale"], "component mapping")
    require_columns(inventory, ["component_id", "component_name", "stock_qty", "unit_cost"], "inventory")

    dates = pd.to_datetime(orders["date"], utc=True, errors="coerce")
    reference = as_of if as_of is not None else dates.max()
    if pd.isna(reference):
        reference = pd.Timestamp.now(tz="UTC")
    reference = pd.Timestamp(reference)
    if reference.tzinfo is None:
        reference = reference.tz_localize("UTC")
    cutoff = reference - pd.Timedelta(days=lookback_days)

    recent = orders.loc[dates.ge(cutoff) & dates.le(reference), ["product_id", "quantity"]].copy()
    recent["quantity"] = pd.to_numeric(recent["quantity"], errors="coerce").fillna(0)
    usage = recent.merge(component_mapping, on="product_id", how="inner")
    usage["units_used"] = usage["quantity"] * usage["units_per_sale"]
    component_sales = usage.groupby("component_id", as_index=False)["units_used"].sum()

    report = inventory.merge(component_sales, on="component_id", how="left")
    report["units_used"] = report["units_used"].fillna(0)
    report["average_daily_sales"] = report["units_used"] / lookback_days
    report["estimated_days_cover"] = (
        report["stock_qty"].div(report["average_daily_sales"].where(report["average_daily_sales"].ne(0)))
        .astype("float64")
        .fillna(9999.0)
        .round(1)
    )
    report["inventory_value"] = (report["stock_qty"] * report["unit_cost"]).round(2)
    report["stock_status"] = pd.cut(
        report["estimated_days_cover"],
        bins=[-float("inf"), 14, 30, 90, float("inf")],
        labels=["Urgent", "Review", "Healthy", "Slow / no recent sales"],
    ).astype("string")
    return report.sort_values(["estimated_days_cover", "component_id"]).reset_index(drop=True)

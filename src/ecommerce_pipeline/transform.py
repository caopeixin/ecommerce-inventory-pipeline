from __future__ import annotations

from pathlib import Path
import pandas as pd

from .validation import clean_text, require_columns


CANONICAL_ORDER_COLUMNS = [
    "order_line_key",
    "order_id",
    "date",
    "platform",
    "order_total",
    "fulfillment_status",
    "product_key",
    "quantity",
    "unit_price",
    "shipping_name",
    "shipping_country",
    "shipping_region",
    "shipping_city",
    "shipping_street",
    "shipping_postcode",
    "inventory_updated",
]

INVALID_MINI_STATUSES = {101, 102, 103, 202, 203, 801, 802}


def load_name_mapping(path: Path) -> dict[str, str]:
    mapping = pd.read_csv(path)
    require_columns(mapping, ["source_name", "canonical_name"], "product name mapping")
    mapping["source_name"] = clean_text(mapping["source_name"])
    mapping["canonical_name"] = clean_text(mapping["canonical_name"])
    return dict(zip(mapping["source_name"], mapping["canonical_name"], strict=False))


def _canonical_product_name(series: pd.Series, mapping: dict[str, str]) -> pd.Series:
    cleaned = clean_text(series)
    return cleaned.replace(mapping)


def normalise_shopify_orders(path: Path, mapping: dict[str, str]) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = [
        "order_id", "paid_at", "total", "refunded_amount", "fulfillment_status",
        "lineitem_name", "lineitem_quantity", "lineitem_price", "financial_status",
        "lineitem_fulfillment_status", "shipping_name", "shipping_country",
        "shipping_region", "shipping_city", "shipping_street", "shipping_postcode",
    ]
    require_columns(df, required, "Shopify orders")

    order_level = [
        "order_id", "paid_at", "total", "refunded_amount", "fulfillment_status",
        "financial_status", "shipping_name", "shipping_country", "shipping_region",
        "shipping_city", "shipping_street", "shipping_postcode",
    ]
    df[order_level] = df[order_level].ffill()
    df["financial_status"] = clean_text(df["financial_status"]).str.lower()
    df["lineitem_fulfillment_status"] = clean_text(df["lineitem_fulfillment_status"]).str.lower()
    df["fulfillment_status"] = clean_text(df["fulfillment_status"]).str.lower()
    df = df[df["financial_status"].ne("refunded")].copy()
    df = df[~(
        df["fulfillment_status"].eq("fulfilled")
        & df["lineitem_fulfillment_status"].eq("pending")
    )].copy()

    df["order_total"] = (
        pd.to_numeric(df["total"], errors="coerce").fillna(0)
        - pd.to_numeric(df["refunded_amount"], errors="coerce").fillna(0)
    )
    df["date"] = pd.to_datetime(df["paid_at"], utc=True, errors="coerce").dt.tz_convert("Europe/London")
    df["product_key"] = _canonical_product_name(df["lineitem_name"], mapping)
    df["quantity"] = pd.to_numeric(df["lineitem_quantity"], errors="coerce").fillna(0).astype(int)
    df["unit_price"] = pd.to_numeric(df["lineitem_price"], errors="coerce").fillna(0.0)
    df["platform"] = "shopify"
    df["order_id"] = clean_text(df["order_id"])
    df["order_line_key"] = (
        "shopify:" + df["order_id"] + ":" + df.groupby("order_id").cumcount().astype(str)
    )
    df["inventory_updated"] = False

    rename = {
        "shipping_region": "shipping_region",
        "shipping_postcode": "shipping_postcode",
    }
    df = df.rename(columns=rename)
    return df[CANONICAL_ORDER_COLUMNS].sort_values("date").reset_index(drop=True)


def _parse_mini_datetime(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns, Europe/London]")
    numeric_mask = numeric.notna()
    if numeric_mask.any():
        result.loc[numeric_mask] = (
            pd.to_datetime(numeric.loc[numeric_mask], unit="s", utc=True)
            .dt.tz_convert("Europe/London")
        )
    text_mask = ~numeric_mask
    if text_mask.any():
        parsed = pd.to_datetime(series.loc[text_mask], utc=True, errors="coerce")
        result.loc[text_mask] = parsed.dt.tz_convert("Europe/London")
    return result


def normalise_mini_orders(
    orders_path: Path,
    items_path: Path,
    regions_path: Path,
    mapping: dict[str, str],
) -> pd.DataFrame:
    orders = pd.read_csv(orders_path)
    items = pd.read_csv(items_path)
    regions = pd.read_csv(regions_path)
    require_columns(
        orders,
        ["id", "order_status", "order_price", "add_time", "consignee", "address", "postcode", "country_id", "region_id", "city_id"],
        "Mini Program orders",
    )
    require_columns(items, ["order_id", "quantity", "product_name", "unit_price"], "Mini Program order items")
    require_columns(regions, ["id", "name"], "regions")

    region_map = dict(zip(regions["id"], regions["name"], strict=False))
    orders["shipping_country"] = orders["country_id"].map(region_map).fillna(orders["country_id"].astype(str))
    orders["shipping_region"] = orders["region_id"].map(region_map).fillna(orders["region_id"].astype(str))
    orders["shipping_city"] = orders["city_id"].map(region_map).fillna(orders["city_id"].astype(str))
    merged = orders.merge(items, left_on="id", right_on="order_id", how="left", validate="one_to_many")
    merged["order_status"] = pd.to_numeric(merged["order_status"], errors="coerce")
    merged = merged[~merged["order_status"].isin(INVALID_MINI_STATUSES)].copy()

    merged["order_id"] = merged["id"].astype("Int64").astype(str)
    merged["date"] = _parse_mini_datetime(merged["add_time"])
    merged["platform"] = "mini_program"
    merged["order_total"] = pd.to_numeric(merged["order_price"], errors="coerce").fillna(0.0)
    merged["fulfillment_status"] = merged["order_status"].astype("Int64").astype(str)
    merged["product_key"] = _canonical_product_name(merged["product_name"], mapping)
    merged["quantity"] = pd.to_numeric(merged["quantity"], errors="coerce").fillna(0).astype(int)
    merged["unit_price"] = pd.to_numeric(merged["unit_price"], errors="coerce").fillna(0.0)
    merged["shipping_name"] = clean_text(merged["consignee"])
    merged["shipping_street"] = clean_text(merged["address"])
    merged["shipping_postcode"] = clean_text(merged["postcode"])
    merged["order_line_key"] = (
        "mini:" + merged["order_id"] + ":" + merged.groupby("order_id").cumcount().astype(str)
    )
    merged["inventory_updated"] = False
    return merged[CANONICAL_ORDER_COLUMNS].sort_values("date").reset_index(drop=True)


def combine_orders(*frames: pd.DataFrame, history: pd.DataFrame | None = None) -> pd.DataFrame:
    incoming = pd.concat(frames, ignore_index=True)
    if history is None or history.empty:
        return incoming.drop_duplicates("order_line_key", keep="last").sort_values("date").reset_index(drop=True)

    require_columns(history, CANONICAL_ORDER_COLUMNS, "order history")
    status_lookup = incoming.set_index("order_line_key")["fulfillment_status"]
    history = history.copy()
    history["fulfillment_status"] = (
        history["order_line_key"].map(status_lookup).fillna(history["fulfillment_status"])
    )
    new_rows = incoming[~incoming["order_line_key"].isin(history["order_line_key"])]
    return (
        pd.concat([history, new_rows], ignore_index=True)
        .drop_duplicates("order_line_key", keep="last")
        .sort_values("date")
        .reset_index(drop=True)
    )


def normalise_shopify_products(path: Path, mapping: dict[str, str]) -> pd.DataFrame:
    df = pd.read_csv(path)
    require_columns(df, ["product_id", "title", "option_value", "sku", "inventory_qty", "status"], "Shopify products")
    df[["product_id", "title", "status"]] = df[["product_id", "title", "status"]].ffill()
    option = clean_text(df["option_value"])
    option = option.mask(option.str.lower().isin({"default title", "nan"}), "")
    base = _canonical_product_name(df["title"], mapping)
    df["product_key"] = base.where(option.eq(""), base + " - " + option)
    result = pd.DataFrame({
        "product_id": "shopify:" + clean_text(df["product_id"]),
        "product_key": df["product_key"],
        "sku": clean_text(df["sku"]),
        "platform": "shopify",
        "inventory_qty": pd.to_numeric(df["inventory_qty"], errors="coerce").fillna(0).astype(int),
        "listing_status": clean_text(df["status"]).str.lower(),
    })
    return result.drop_duplicates(["platform", "product_key"], keep="first")


def normalise_mini_products(products_path: Path, variants_path: Path, mapping: dict[str, str]) -> pd.DataFrame:
    products = pd.read_csv(products_path)
    variants = pd.read_csv(variants_path)
    require_columns(products, ["id", "name", "is_on_sale"], "Mini Program products")
    require_columns(variants, ["id", "product_id", "option_value", "sku", "inventory_qty", "is_deleted"], "Mini Program variants")
    merged = products.merge(variants, left_on="id", right_on="product_id", how="inner", validate="one_to_many")
    base = _canonical_product_name(merged["name"], mapping)
    option = clean_text(merged["option_value"])
    product_key = base.where(option.eq(""), base + " - " + option)
    result = pd.DataFrame({
        "product_id": "mini:" + merged["id_y"].astype(str),
        "product_key": product_key,
        "sku": clean_text(merged["sku"]),
        "platform": "mini_program",
        "inventory_qty": pd.to_numeric(merged["inventory_qty"], errors="coerce").fillna(0).astype(int),
        "listing_status": merged["is_on_sale"].map({1: "active", 0: "draft"}).fillna("unknown"),
    })
    return result.drop_duplicates(["platform", "product_key"], keep="first")


def build_product_catalogue(*frames: pd.DataFrame) -> pd.DataFrame:
    return pd.concat(frames, ignore_index=True).sort_values(["product_key", "platform"]).reset_index(drop=True)


def attach_product_ids(orders: pd.DataFrame, catalogue: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    crosswalk = (
        catalogue.sort_values(["platform", "product_key"])
        .drop_duplicates(["platform", "product_key"], keep="first")
        [["platform", "product_key", "product_id"]]
    )
    joined = orders.merge(
        crosswalk,
        on=["platform", "product_key"],
        how="left",
        validate="many_to_one",
    )
    unmatched = joined[joined["product_id"].isna()].copy()
    return joined, unmatched

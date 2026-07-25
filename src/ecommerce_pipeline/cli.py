from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

from .config import DatabaseSettings
from .extract import extract_allowed_tables
from .inventory import apply_inventory_updates, build_replenishment_report
from .reporting import monthly_sales_summary, profitability_summary, unfulfilled_orders
from .transform import (
    attach_product_ids,
    build_product_catalogue,
    combine_orders,
    load_name_mapping,
    normalise_mini_orders,
    normalise_mini_products,
    normalise_shopify_orders,
    normalise_shopify_products,
)


def run_demo(data_dir: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    mapping = load_name_mapping(data_dir / "product_name_mapping.csv")
    shopify_orders = normalise_shopify_orders(data_dir / "shopify_orders.csv", mapping)
    mini_orders = normalise_mini_orders(
        data_dir / "mini_orders.csv",
        data_dir / "mini_order_items.csv",
        data_dir / "regions.csv",
        mapping,
    )
    orders = combine_orders(shopify_orders, mini_orders)

    shopify_products = normalise_shopify_products(data_dir / "shopify_products.csv", mapping)
    mini_products = normalise_mini_products(
        data_dir / "mini_products.csv", data_dir / "mini_variants.csv", mapping
    )
    catalogue = build_product_catalogue(shopify_products, mini_products)
    orders_with_products, unmatched = attach_product_ids(orders, catalogue)

    component_mapping = pd.read_csv(data_dir / "component_mapping.csv")
    inventory = pd.read_csv(data_dir / "inventory.csv")
    updated_orders, updated_inventory, inventory_exceptions = apply_inventory_updates(
        orders_with_products, component_mapping, inventory
    )
    replenishment = build_replenishment_report(
        updated_orders,
        component_mapping,
        updated_inventory,
        as_of=updated_orders["date"].max(),
    )

    updated_orders.to_csv(output_dir / "combined_orders.csv", index=False)
    catalogue.to_csv(output_dir / "product_catalogue.csv", index=False)
    unmatched.to_csv(output_dir / "unmatched_order_lines.csv", index=False)
    updated_inventory.to_csv(output_dir / "inventory_updated.csv", index=False)
    inventory_exceptions.to_csv(output_dir / "inventory_exceptions.csv", index=False)
    monthly_sales_summary(updated_orders).to_csv(output_dir / "monthly_sales_summary.csv", index=False)
    profitability_summary(updated_orders, component_mapping, inventory).to_csv(
        output_dir / "profitability_summary.csv", index=False
    )
    unfulfilled_orders(updated_orders).to_csv(output_dir / "unfulfilled_orders.csv", index=False)
    replenishment.to_csv(output_dir / "replenishment_report.csv", index=False)

    print(f"Demo completed. Reports written to: {output_dir}")
    print(f"Order lines: {len(updated_orders)}")
    print(f"Unmatched order lines: {len(unmatched)}")
    print(f"Inventory exceptions: {len(inventory_exceptions)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="E-commerce inventory and reporting pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    demo = subparsers.add_parser("demo", help="Run the pipeline with synthetic sample data")
    demo.add_argument("--data-dir", type=Path, default=Path("data/sample"))
    demo.add_argument("--output-dir", type=Path, default=Path("outputs/demo"))

    extract = subparsers.add_parser("extract-db", help="Export allow-listed tables using .env settings")
    extract.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "demo":
        run_demo(args.data_dir, args.output_dir)
    elif args.command == "extract-db":
        written = extract_allowed_tables(DatabaseSettings.from_env(), args.output_dir)
        print(f"Exported {len(written)} tables to {args.output_dir}")


if __name__ == "__main__":
    main()

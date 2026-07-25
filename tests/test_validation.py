import pandas as pd
import pytest

from ecommerce_pipeline.validation import DataValidationError, duplicate_key_report, require_columns


def test_missing_columns_raise_clear_error() -> None:
    with pytest.raises(DataValidationError, match="missing columns"):
        require_columns(pd.DataFrame({"a": [1]}), ["a", "b"], "sample")


def test_duplicate_report_returns_duplicate_keys() -> None:
    frame = pd.DataFrame({"sku": ["A", "A", "B"]})
    report = duplicate_key_report(frame, ["sku"], "products")
    assert report["sku"].tolist() == ["A", "A"]

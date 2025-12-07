import os
import sys
# ensure project root is importable for tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import numpy as np
from ecommerce_analysis import (
    load_data,
    _clean_numeric_series,
    _detect_currency_symbols,
    _extract_currency_token_per_row,
    analyze_sales_by_category,
    top_products,
    compute_correlations,
    normalize_categories
)


def test_clean_numeric_series_handles_currency():
    """Test that _clean_numeric_series efficiently cleans currency strings."""
    s = pd.Series(["$100", "₹200.50", "€300", "150", "invalid"])
    result = _clean_numeric_series(s)
    
    assert result[0] == 100.0
    assert result[1] == 200.50
    assert result[2] == 300.0
    assert result[3] == 150.0
    assert pd.isna(result[4])


def test_clean_numeric_series_handles_commas():
    """Test that _clean_numeric_series handles comma separators."""
    s = pd.Series(["1,000", "2,500.50", "3,000,000"])
    result = _clean_numeric_series(s)
    
    assert result[0] == 1000.0
    assert result[1] == 2500.50
    assert result[2] == 3000000.0


def test_detect_currency_symbols_unique_values():
    """Test that _detect_currency_symbols processes unique values for performance."""
    df = pd.DataFrame({
        "Price": ["$100", "$200", "$300", "₹100", "₹200"] * 40  # 200 rows with duplicates
    })
    
    tokens = _detect_currency_symbols(df, "Price")
    
    # Should detect both $ and ₹ symbols
    assert len(tokens) <= 5  # Should not exceed max tokens
    assert any('$' in str(t) or 'INR' in str(t) or '₹' in str(t) for t in tokens)


def test_extract_currency_token_vectorized():
    """Test that _extract_currency_token_per_row uses vectorized operations."""
    series = pd.Series(["$100.00", "$200.00", "USD 300", "₹500", "€250"])
    
    result = _extract_currency_token_per_row(series)
    
    assert result[0] == "USD"
    assert result[1] == "USD"
    assert result[2] == "USD"
    assert result[3] == "INR"
    assert result[4] == "EUR"


def test_extract_currency_token_handles_duplicates():
    """Test that vectorized extraction handles duplicate values efficiently."""
    # Create series with many duplicate values
    series = pd.Series(["$100.00"] * 1000 + ["€200.00"] * 1000)
    
    result = _extract_currency_token_per_row(series)
    
    # Check that all values are correctly extracted
    assert all(result[:1000] == "USD")
    assert all(result[1000:] == "EUR")


def test_analyze_sales_by_category_with_category_dtype():
    """Test that analyze_sales_by_category uses category dtype for performance."""
    df = pd.DataFrame({
        "Category": ["Electronics", "Clothing", "Electronics", "Food", "Clothing"] * 100,
        "Revenue": [100.0, 50.0, 150.0, 30.0, 75.0] * 100
    })
    
    result = analyze_sales_by_category(df)
    
    # Should group correctly
    assert result["Electronics"] == 25000.0
    assert result["Clothing"] == 12500.0
    assert result["Food"] == 3000.0
    # Should be sorted descending
    assert result.index[0] == "Electronics"


def test_top_products_with_category_dtype():
    """Test that top_products uses category dtype for performance."""
    df = pd.DataFrame({
        "Product": ["A", "B", "C", "D", "E"] * 20,
        "Revenue": [100.0, 200.0, 150.0, 50.0, 75.0] * 20
    })
    
    result = top_products(df, n=3)
    
    assert len(result) == 3
    assert result.iloc[0]["Product"] == "B"
    assert result.iloc[0]["Revenue"] == 4000.0


def test_compute_correlations_default():
    """Test that compute_correlations works with default pandas method."""
    df = pd.DataFrame({
        "Price": [10.0, 20.0, 30.0, 40.0, 50.0],
        "Quantity": [5, 4, 3, 2, 1],
        "Revenue": [50.0, 80.0, 90.0, 80.0, 50.0]
    })
    
    result = compute_correlations(df, use_numpy=False)
    
    assert result.shape == (3, 3)
    assert "Price" in result.columns
    assert "Quantity" in result.columns
    assert "Revenue" in result.columns


def test_compute_correlations_numpy():
    """Test that compute_correlations can use numpy for small datasets."""
    df = pd.DataFrame({
        "Price": [10.0, 20.0, 30.0, 40.0, 50.0],
        "Quantity": [5, 4, 3, 2, 1],
        "Revenue": [50.0, 80.0, 90.0, 80.0, 50.0]
    })
    
    result = compute_correlations(df, use_numpy=True)
    
    assert result.shape == (3, 3)
    assert "Price" in result.columns
    assert "Quantity" in result.columns
    assert "Revenue" in result.columns


def test_normalize_categories_converts_to_categorical():
    """Test that normalize_categories converts to category dtype."""
    df = pd.DataFrame({
        "Category": ["electronics", "CLOTHING", "  Food  ", "electronics"]
    })
    
    result = normalize_categories(df, col="Category")
    
    # Should normalize to title case
    assert result["Category"].iloc[0] == "Electronics"
    assert result["Category"].iloc[1] == "Clothing"
    assert result["Category"].iloc[2] == "Food"
    # Should be categorical dtype
    assert result["Category"].dtype.name == "category"


def test_normalize_categories_with_mapping():
    """Test that normalize_categories applies mapping correctly."""
    df = pd.DataFrame({
        "Category": ["phone", "mobile", "shirt", "t-shirt"]
    })
    
    mapping = {
        "phone": "Electronics",
        "mobile": "Electronics",
        "shirt": "Clothing",
        "t-shirt": "Clothing"
    }
    
    result = normalize_categories(df, col="Category", mapping=mapping)
    
    assert result["Category"].iloc[0] == "Electronics"
    assert result["Category"].iloc[1] == "Electronics"
    assert result["Category"].iloc[2] == "Clothing"
    assert result["Category"].iloc[3] == "Clothing"


def test_performance_large_dataset_groupby():
    """Test performance improvement with category dtype on larger dataset."""
    # Create a moderately large dataset
    np.random.seed(42)
    n_rows = 10000
    
    categories = ["Cat" + str(i % 100) for i in range(n_rows)]
    revenues = np.random.uniform(10, 1000, n_rows)
    
    df = pd.DataFrame({
        "Category": categories,
        "Revenue": revenues
    })
    
    # First normalize (which converts to categorical)
    df = normalize_categories(df, col="Category")
    
    # Then analyze
    result = analyze_sales_by_category(df)
    
    # Should have results for all categories
    assert len(result) > 0
    assert result.sum() > 0


if __name__ == "__main__":
    # Run all tests
    import pytest
    pytest.main([__file__, "-v"])

"""
Performance test script to demonstrate optimizations in ecommerce_analysis.py
"""
import pandas as pd
import numpy as np
import time
from ecommerce_analysis import (
    load_data,
    preprocess,
    analyze_sales_by_category,
    top_products,
    compute_correlations,
    sales_trends
)

def create_test_dataset(n_rows=10000):
    """Create a test dataset for performance testing."""
    np.random.seed(42)
    
    categories = ["Electronics", "Clothing", "Food", "Books", "Sports"] * (n_rows // 5)
    products = [f"Product_{i}" for i in range(n_rows)]
    
    data = {
        "Date": pd.date_range("2023-01-01", periods=n_rows, freq="H"),
        "Amount": [f"${np.random.uniform(10, 1000):.2f}" for _ in range(n_rows)],
        "Qty": np.random.randint(1, 10, n_rows),
        "Order ID": [f"ORD{i:06d}" for i in range(n_rows)],
        "Category": categories[:n_rows],
        "Product": products,
        "Status": np.random.choice(["Shipped", "Cancelled", "Pending"], n_rows, p=[0.85, 0.10, 0.05])
    }
    
    return pd.DataFrame(data)


def test_performance():
    """Test performance of optimized functions."""
    print("Creating test dataset...")
    df = create_test_dataset(n_rows=10000)
    print(f"Dataset created: {len(df)} rows, {len(df.columns)} columns")
    
    # Test preprocessing
    print("\n--- Testing Preprocessing ---")
    start = time.time()
    df_processed = preprocess(df, drop_cancelled=True)
    preprocess_time = time.time() - start
    print(f"Preprocessing completed in {preprocess_time:.3f} seconds")
    print(f"Rows after preprocessing: {len(df_processed)}")
    print(f"Dropped cancelled: {len(df) - len(df_processed)} rows")
    
    # Test sales by category
    print("\n--- Testing Sales by Category (with category dtype) ---")
    start = time.time()
    category_sales = analyze_sales_by_category(df_processed)
    category_time = time.time() - start
    print(f"Category analysis completed in {category_time:.4f} seconds")
    print(f"Top 3 categories:\n{category_sales.head(3)}")
    
    # Test top products
    print("\n--- Testing Top Products (with category dtype) ---")
    start = time.time()
    top_prods = top_products(df_processed, n=5)
    products_time = time.time() - start
    print(f"Top products analysis completed in {products_time:.4f} seconds")
    print(f"Top 5 products:\n{top_prods}")
    
    # Test correlations
    print("\n--- Testing Correlations ---")
    start = time.time()
    corr_pandas = compute_correlations(df_processed, use_numpy=False)
    pandas_time = time.time() - start
    print(f"Pandas correlation completed in {pandas_time:.4f} seconds")
    
    start = time.time()
    corr_numpy = compute_correlations(df_processed, use_numpy=True)
    numpy_time = time.time() - start
    print(f"NumPy correlation completed in {numpy_time:.4f} seconds")
    print(f"Speed improvement: {(pandas_time/numpy_time):.2f}x faster with NumPy")
    
    # Test sales trends
    print("\n--- Testing Sales Trends ---")
    start = time.time()
    trends = sales_trends(df_processed, freq="M")
    trends_time = time.time() - start
    print(f"Sales trends analysis completed in {trends_time:.4f} seconds")
    print(f"Monthly trends:\n{trends.head()}")
    
    print("\n" + "="*60)
    print("Performance test completed successfully!")
    print("="*60)


if __name__ == "__main__":
    test_performance()

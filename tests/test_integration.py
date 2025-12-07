"""
Integration test to verify all optimizations work together correctly.
"""
import os
import sys
# ensure project root is importable for tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import numpy as np
import tempfile
from ecommerce_analysis import (
    load_data,
    preprocess,
    analyze_sales_by_category,
    top_products,
    compute_correlations,
    sales_trends,
    normalize_categories,
    visualize_all
)
import matplotlib.pyplot as plt


def test_full_pipeline():
    """Test the complete analysis pipeline with all optimizations."""
    
    # Create a temporary CSV file
    np.random.seed(42)
    n_rows = 1000
    
    data = {
        'Date': pd.date_range('2023-01-01', periods=n_rows, freq='h').strftime('%Y-%m-%d'),
        'Amount': [f"${np.random.uniform(10, 1000):.2f}" for _ in range(n_rows)],
        'Qty': np.random.randint(1, 10, n_rows),
        'Order ID': [f"ORD{i:06d}" for i in range(n_rows)],
        'Category': np.random.choice(['Electronics', 'Clothing', 'Food', 'Books'], n_rows),
        'Product': [f"Product_{i}" for i in range(n_rows)],
        'Status': np.random.choice(['Shipped', 'Cancelled', 'Pending'], n_rows, p=[0.8, 0.15, 0.05])
    }
    
    df_temp = pd.DataFrame(data)
    
    # Save to temporary file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        temp_file = f.name
        df_temp.to_csv(f, index=False)
    
    try:
        # Step 1: Load data
        print("Step 1: Loading data...")
        df = load_data(temp_file)
        assert len(df) == n_rows
        print(f"✓ Loaded {len(df)} rows")
        
        # Step 2: Preprocess with drop_cancelled
        print("\nStep 2: Preprocessing...")
        initial_count = len(df)
        df_processed = preprocess(df, drop_cancelled=True)
        dropped = initial_count - len(df_processed)
        assert dropped > 0, "Should have dropped some cancelled orders"
        print(f"✓ Preprocessed data, dropped {dropped} cancelled orders")
        
        # Verify category dtype conversion
        assert df_processed['Category'].dtype.name == 'category'
        print("✓ Category column converted to categorical dtype")
        
        # Step 3: Sales by category (uses category dtype optimization)
        print("\nStep 3: Analyzing sales by category...")
        category_sales = analyze_sales_by_category(df_processed)
        assert len(category_sales) > 0
        assert category_sales.sum() > 0
        print(f"✓ Analyzed {len(category_sales)} categories")
        print(f"  Top category: {category_sales.index[0]} with ${category_sales.iloc[0]:.2f}")
        
        # Step 4: Top products (uses category dtype optimization)
        print("\nStep 4: Finding top products...")
        top_prods = top_products(df_processed, n=5)
        assert len(top_prods) == 5
        assert all(top_prods['Revenue'] > 0)
        print(f"✓ Found top 5 products")
        print(f"  #1: {top_prods.iloc[0]['Product']} with ${top_prods.iloc[0]['Revenue']:.2f}")
        
        # Step 5: Correlations (test both methods)
        print("\nStep 5: Computing correlations...")
        corr_pandas = compute_correlations(df_processed, use_numpy=False)
        corr_numpy = compute_correlations(df_processed, use_numpy=True)
        assert corr_pandas.shape == (3, 3)
        assert corr_numpy.shape == (3, 3)
        # Results should be very similar
        diff = (corr_pandas - corr_numpy).abs().max().max()
        assert diff < 0.01, f"Correlation methods differ too much: {diff}"
        print("✓ Correlations computed with pandas and numpy (results match)")
        
        # Step 6: Sales trends
        print("\nStep 6: Computing sales trends...")
        trends = sales_trends(df_processed, freq='M')
        assert len(trends) > 0
        assert 'OrderDate' in trends.columns
        assert 'Revenue' in trends.columns
        print(f"✓ Computed trends for {len(trends)} periods")
        
        # Step 7: Normalize categories (test with mapping)
        print("\nStep 7: Testing category normalization...")
        df_test = pd.DataFrame({
            'Category': ['electronics', 'ELECTRONICS', 'phone', 'mobile']
        })
        mapping = {'phone': 'Electronics', 'mobile': 'Electronics'}
        df_normalized = normalize_categories(df_test, mapping=mapping)
        assert df_normalized['Category'].iloc[0] == 'Electronics'
        assert df_normalized['Category'].iloc[2] == 'Electronics'
        assert df_normalized['Category'].dtype.name == 'category'
        print("✓ Category normalization and mapping works correctly")
        
        # Step 8: Visualize all (create dummy figures)
        print("\nStep 8: Testing visualization...")
        fig1, ax1 = plt.subplots(figsize=(6, 4))
        ax1.plot([1, 2, 3], [1, 2, 3])
        ax1.set_title("Test Plot 1")
        
        fig2, ax2 = plt.subplots(figsize=(6, 4))
        ax2.bar(['A', 'B', 'C'], [1, 2, 3])
        ax2.set_title("Test Plot 2")
        
        figures = [(fig1, 'test_plot_1'), (fig2, 'test_plot_2')]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_folder = visualize_all(df_processed, out=tmpdir, figures=figures)
            assert os.path.exists(output_folder)
            assert os.path.exists(os.path.join(output_folder, 'manifest.json'))
            assert os.path.exists(os.path.join(output_folder, 'test_plot_1.png'))
            assert os.path.exists(os.path.join(output_folder, 'test_plot_2.png'))
            print(f"✓ Visualizations saved to {output_folder}")
        
        print("\n" + "="*60)
        print("✓ All integration tests passed successfully!")
        print("="*60)
        
    finally:
        # Cleanup temporary file
        if os.path.exists(temp_file):
            os.unlink(temp_file)


def test_large_dataset_performance():
    """Test performance with a larger dataset."""
    print("\n" + "="*60)
    print("Performance Test with Larger Dataset")
    print("="*60)
    
    np.random.seed(42)
    n_rows = 50000
    
    print(f"\nCreating dataset with {n_rows:,} rows...")
    
    data = {
        'Date': pd.date_range('2022-01-01', periods=n_rows, freq='15min').strftime('%Y-%m-%d'),
        'Amount': [f"${np.random.uniform(10, 1000):.2f}" for _ in range(n_rows)],
        'Qty': np.random.randint(1, 10, n_rows),
        'Order ID': [f"ORD{i:06d}" for i in range(n_rows)],
        'Category': np.random.choice(['Electronics', 'Clothing', 'Food', 'Books', 'Sports'], n_rows),
        'Product': [f"Product_{i % 500}" for i in range(n_rows)],  # 500 unique products
        'Status': np.random.choice(['Shipped', 'Cancelled'], n_rows, p=[0.9, 0.1])
    }
    
    df = pd.DataFrame(data)
    
    # Preprocess
    import time
    start = time.time()
    df_processed = preprocess(df, drop_cancelled=True)
    preprocess_time = time.time() - start
    print(f"✓ Preprocessing: {preprocess_time:.3f}s for {len(df_processed):,} rows")
    
    # Category analysis with category dtype
    start = time.time()
    category_sales = analyze_sales_by_category(df_processed)
    category_time = time.time() - start
    print(f"✓ Category analysis: {category_time:.4f}s for {len(category_sales)} categories")
    
    # Top products with category dtype
    start = time.time()
    top_prods = top_products(df_processed, n=10)
    products_time = time.time() - start
    print(f"✓ Top products: {products_time:.4f}s for 10 products")
    
    # Trends
    start = time.time()
    trends = sales_trends(df_processed, freq='D')
    trends_time = time.time() - start
    print(f"✓ Sales trends: {trends_time:.4f}s for {len(trends)} periods")
    
    print("\n✓ Large dataset performance test completed successfully!")


if __name__ == "__main__":
    # Run integration test
    test_full_pipeline()
    
    # Run performance test
    test_large_dataset_performance()

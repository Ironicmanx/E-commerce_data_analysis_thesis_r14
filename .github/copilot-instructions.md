# Copilot Instructions for E-commerce Data Analysis Thesis Project

## Project Overview

This is a Python-based e-commerce data analysis project developed as part of a thesis. The project analyzes sales data from e-commerce platforms (specifically Amazon sales data) and provides insights through data preprocessing, analysis, and visualization.

**Key Features:**
- Automated data preprocessing with schema detection
- Sales analysis by category, time trends, and products
- Interactive Streamlit dashboard with drag-and-drop CSV upload
- Automated visualization generation (600x400px figures)
- Support for multiple date formats and currency handling
- Data cleaning and normalization

## Tech Stack

**Core Libraries:**
- **pandas**: Data manipulation and analysis
- **numpy**: Numerical operations
- **matplotlib**: Static visualizations
- **seaborn**: Statistical data visualization
- **streamlit**: Interactive web dashboard

**Python Version:** Python 3.x (assumed 3.8+)

## Project Structure

```
.
├── app.py                      # Streamlit dashboard application
├── ecommerce_analysis.py       # Core analysis and preprocessing logic
├── tests/
│   └── test_preprocess_basic.py # Basic preprocessing tests
├── data/                       # CSV data files (gitignored)
├── figures/                    # Generated visualization outputs (gitignored)
├── analysis_summary.txt        # Generated analysis summary
└── .gitignore                  # Git ignore rules
```

## Code Organization

### `ecommerce_analysis.py` (Core Module)
This is the main analysis module containing:

**Data Loading & Preprocessing:**
- `load_data()`: Load CSV files with auto-discovery
- `detect_schema()`: Auto-detect column mappings (date, price, qty, order_id, category, status)
- `preprocess()`: Comprehensive preprocessing pipeline including:
  - Date parsing with multiple format support
  - Numeric cleaning for price and quantity
  - Currency symbol detection and handling
  - Status-based filtering (cancelled/refunded orders)
  - Revenue calculation (Price × Quantity)
  - Category normalization
  - Order aggregate computation

**Analysis Functions:**
- `analyze_sales_by_category()`: Revenue aggregation by product category
- `sales_trends()`: Time-series aggregation (monthly/weekly/daily)
- `top_products()`: Top N products by revenue
- `compute_correlations()`: Correlation matrix for numeric columns
- `compute_order_aggregates()`: Per-order metrics (AOV, items per order)

**Visualization:**
- `visualize_all()`: Generate and save all analysis plots to timestamped folders
- Includes manifest.json for reproducibility
- All figures saved at 300 DPI for publication quality

**Utilities:**
- `normalize_categories()`: Category string normalization
- `save_summary()`: Export text summaries
- `quick_inspect()`: Manual data inspection helper

### `app.py` (Streamlit Dashboard)
Interactive dashboard with:
- Drag-and-drop CSV upload
- Real-time data preprocessing
- KPI metrics display (Total Sales, Orders, AOV, Units)
- Interactive visualizations (600x400px for web)
- Export functionality for figures
- Configurable options (drop cancelled, aggregation frequency, top N)

## Development Workflow

### Running the Application

**Streamlit Dashboard:**
```bash
streamlit run app.py
```

**Direct Analysis (command-line):**
```bash
python ecommerce_analysis.py
```

### Testing

Tests are located in `tests/` directory. The project uses basic Python imports for testing.

**Running Tests:**
```bash
# If pytest is installed:
pytest tests/ -v

# Direct execution:
python tests/test_preprocess_basic.py
```

**Test Coverage:**
- Schema detection validation
- Preprocessing logic (revenue calculation, cancelled order filtering)
- Default value handling

## Coding Conventions

### Python Style
- Follow PEP 8 style guidelines
- Use type hints where applicable (e.g., `Optional[str]`, `pd.DataFrame`)
- Docstrings for all public functions
- Prefer explicit error handling with try/except blocks

### Naming Conventions
- Functions: `snake_case` (e.g., `load_data`, `analyze_sales_by_category`)
- Variables: `snake_case` (e.g., `df`, `cat_plot`, `total_sales`)
- Constants: `UPPER_SNAKE_CASE` (if used)
- Private helpers: prefix with `_` (e.g., `_clean_numeric_series`, `_fig_600x400`)

### Data Processing Conventions
- Always use `.copy()` when modifying DataFrames to avoid SettingWithCopyWarning
- Use `errors='coerce'` for numeric conversions to handle invalid values gracefully
- Prefer `pd.to_datetime(..., errors='coerce')` for date parsing
- Use `low_memory=False` when reading large CSVs with pandas

### Visualization Conventions
- Use seaborn's "whitegrid" style: `sns.set(style="whitegrid")`
- Default figure size: 10x6 inches (can be customized)
- Dashboard figures: 600x400px (6.0x4.0 inches at 100 DPI)
- Export figures: 300 DPI for publication quality
- Use `plt.tight_layout()` before saving
- Close figures after saving: `plt.close()`

## Important Data Schema Notes

The project handles **flexible schemas** through auto-detection:

**Expected Column Patterns:**
- **Date**: "Date", "Order Date", "OrderDate"
- **Price**: "Amount", "Price", "Total"
- **Quantity**: "Qty", "Quantity", "Units"
- **Order ID**: "Order ID", "OrderID", "Order"
- **Category**: "Category", "Cat"
- **Status**: "Status" (used for filtering cancelled/refunded orders)
- **Product**: "Product", "Item", "Title", "Style", "ASIN"

**Computed Columns:**
- `Revenue`: Calculated as Price × Quantity
- `OrderDate`: Parsed datetime column
- `YearMonth`: String representation for monthly aggregation

## Common Patterns

### Adding New Analysis Functions
1. Define function in `ecommerce_analysis.py`
2. Return appropriate data structure (Series, DataFrame)
3. Handle missing columns gracefully (return empty Series/DataFrame)
4. Add tests in `tests/test_preprocess_basic.py`
5. Integrate into dashboard in `app.py` if needed

### Adding New Visualizations
1. Add plot generation in `visualize_all()` function
2. Use helper functions like `_fig_600x400()` for consistency
3. Save figure with descriptive filename
4. Add filename to `saved_files` list for manifest
5. Consider adding to Streamlit dashboard

## Dependencies

Key dependencies (install with pip):
```
pandas
numpy
matplotlib
seaborn
streamlit
```

Optional:
- pytest (for testing)

## Data Privacy and Security

- **DO NOT commit raw data files** (`.csv`, `.xlsx`, `.parquet` files are gitignored)
- **DO NOT commit generated figures** (`figures/` directory is gitignored)
- Cleaned data files with prefix `cleaned_*.csv` are also gitignored
- Be cautious with customer/order data - anonymize if sharing externally

## File Handling

### Gitignored Items
- Python cache: `__pycache__/`, `*.pyc`
- Virtual environments: `.venv/`, `venv/`, `env/`
- Data files: `data/*.csv`, `data/*.xlsx`, etc.
- Generated outputs: `figures/`, `data/cleaned_*.csv`
- Jupyter notebooks: `*.ipynb`, `.ipynb_checkpoints/`
- IDE files: `.vscode/`, `.idea/`
- Test artifacts: `.pytest_cache/`, coverage reports

## Tips for Contributors

1. **Always test preprocessing** with sample data before running on large datasets
2. **Use `quick_inspect()` function** to manually inspect raw data formats
3. **Check for multiple currencies** - the code detects currency symbols but warns about mismatches
4. **Validate date parsing** - multiple formats are supported but edge cases may need manual review
5. **Use timestamped output folders** - `visualize_all()` creates dated subfolders for reproducibility
6. **Review manifest.json** - contains metadata about each analysis run

## Troubleshooting

**Common Issues:**

1. **"No module named 'pandas'" or similar**: Install dependencies
   ```bash
   pip install pandas numpy matplotlib seaborn streamlit
   ```

2. **Date parsing failures**: Check `OrderDate` column for unusual formats. The code tries both `infer` and `dayfirst=True`

3. **Numeric parsing issues**: The code strips currency symbols and non-numeric characters. Check warnings about unparsable values

4. **Empty visualizations**: Ensure data has required columns (Category, OrderDate, Product, Revenue)

5. **Streamlit context errors**: Always run dashboard with `streamlit run app.py`, not `python app.py`

## Future Improvements (Potential Areas)

- Add more statistical tests and validation
- Implement customer segmentation analysis
- Add forecasting capabilities (ARIMA, Prophet)
- Create more interactive Plotly visualizations
- Add data quality reports
- Implement automated data validation rules
- Add support for multiple file formats (Excel, Parquet)
- Create comprehensive test suite with fixtures

---

When making changes to this codebase, prioritize:
1. **Data integrity**: Preserve original data, work on copies
2. **Backward compatibility**: Maintain existing API contracts
3. **Error handling**: Graceful degradation when data is missing or malformed
4. **Documentation**: Update docstrings and this guide when adding features
5. **Testing**: Add tests for new preprocessing or analysis logic

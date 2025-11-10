# E-commerce Data Analysis Dashboard

A Python-based e-commerce sales data analysis tool with an interactive Streamlit dashboard for visualizing sales trends, category performance, and generating automated reports. copilot generated so take that into account.

## Features

- 📊 **Interactive Dashboard**: Streamlit-powered web interface with drag-and-drop CSV upload
- 📈 **Sales Analysis**: Revenue trends, category breakdowns, and top products
- 🔄 **Automatic Data Preprocessing**: Smart schema detection and data cleaning
- 💰 **Multi-Currency Support**: Handles multiple currency formats (INR, USD, etc.)
- 📅 **Flexible Date Parsing**: Robust date parsing with automatic format detection
- 🎨 **Export-Ready Visualizations**: High-quality PNG exports with metadata
- 📋 **Order Analytics**: Order aggregation and Average Order Value (AOV) calculation

## Installation

### Prerequisites

- Python 3.7+
- pip package manager

### Setup

1. Clone the repository:
```bash
git clone https://github.com/Ironicmanx/E-commerce_data_analysis_thesis_r14.git
cd E-commerce_data_analysis_thesis_r14
```

2. Install required packages:
```bash
pip install pandas numpy matplotlib seaborn streamlit
```

## Usage

### Running the Streamlit Dashboard

Start the interactive dashboard with:

```bash
streamlit run app.py
```

This will launch the dashboard in your default web browser. You'll see:

```
👋 Welcome to Streamlit!

  You can now view your Streamlit app in your browser.
  Local URL: http://localhost:8501
  Network URL: http://192.168.1.x:8501
```

### Using the Dashboard

1. **Upload Data**: Drag and drop a CSV file or specify a file path
2. **Configure Options**: 
   - Toggle "Drop cancelled/refunded rows"
   - Select aggregation frequency (Monthly, Weekly, Daily)
   - Adjust number of top categories to display
3. **View Insights**: Explore revenue trends, category performance, and top products
4. **Export Figures**: Save visualizations to timestamped folders

### Command-Line Analysis

For batch processing without the UI:

```bash
python ecommerce_analysis.py
```

This will:
- Load data from the `data/` directory
- Preprocess and clean the data
- Generate analysis summaries
- Save visualizations to `figures/` directory

## Key Features & Technical Details

### Robust Date Parsing

The system uses intelligent date parsing with fallback mechanisms:

```python
parsed = pd.to_datetime(df[date_col], errors="coerce")
```

This command is crucial for handling various date formats. If initial parsing fails for >25% of dates, the system automatically retries with `dayfirst=True` for international date formats.

### Currency Detection

The preprocessor automatically detects and handles multiple currencies:

```
Warning: multiple currency/symbol tokens detected in price column sample: {'nan', 'INR'}
```

The system:
- Strips currency symbols (₹, $, INR, etc.)
- Coerces values to numeric format
- Reports detected currency types for transparency

### Order Tracking

Automatic OrderID detection and validation:

```
OrderID present: True unique orders: 120378
```

Provides metrics like:
- Total unique orders
- Average Order Value (AOV)
- Orders summary statistics

## Project Structure

```
E-commerce_data_analysis_thesis_r14/
├── app.py                      # Streamlit dashboard application
├── ecommerce_analysis.py       # Core analysis and preprocessing functions
├── analysis_summary.txt        # Generated summary (auto-created)
├── tests/
│   └── test_preprocess_basic.py  # Unit tests for preprocessing
├── data/                       # Place your CSV files here (gitignored)
├── figures/                    # Generated visualizations (gitignored)
└── README.md                   # This file
```

## Data Requirements

Your CSV file should contain columns similar to:

- **Date/Order Date**: Transaction date (various formats supported)
- **Amount/Price**: Price per item (supports currency symbols)
- **Qty/Quantity**: Number of items
- **Order ID**: Unique order identifier
- **Category**: Product category
- **Status**: Order status (Shipped, Cancelled, etc.)
- **Product**: Product name/SKU

The system uses intelligent schema detection, so exact column names may vary.

## Analysis Outputs

### Dashboard Metrics

- **Total Sales**: Aggregate revenue
- **Unique Orders**: Number of distinct orders
- **Average Order Value (AOV)**: Mean revenue per order
- **Total Units**: Quantity sold

### Visualizations

1. **Revenue by Category**: Horizontal bar chart with percentages
2. **Revenue Trend**: Time series line chart (daily/weekly/monthly)
3. **Top Products**: Table of best-selling products by revenue
4. **Correlation Heatmap**: Price, Quantity, Revenue correlations

### Export Format

When exporting figures, a timestamped folder is created with:
- High-resolution PNG files (300 DPI)
- `manifest.json`: Metadata and dataset summary
- `summary.txt`: Human-readable summary

## Configuration

### Preprocessing Options

The `preprocess()` function accepts several parameters:

```python
df = preprocess(
    df,
    schema=schema,           # Custom column mapping
    drop_cancelled=True,     # Remove cancelled orders
    fill_price_zero=True,    # Fill missing prices with 0
    qty_default=1           # Default quantity when missing
)
```

### Visualization Settings

Dashboard figures are sized at **600x400 pixels** for optimal viewing.

Exported figures use:
- DPI: 300 (print quality)
- Format: PNG with tight bounding boxes
- Color schemes: Viridis palette

## Testing

Run unit tests with:

```bash
python -m pytest tests/
```

Or test individual modules:

```bash
python tests/test_preprocess_basic.py
```

## Common Issues & Solutions

### Issue: Date parsing warnings

```
Warning: many OrderDate values could not be parsed. Sample unparsable strings: [...]
```

**Solution**: The system automatically tries alternative parsing strategies. Check the sample strings shown and ensure your date column uses a consistent format.

### Issue: Multiple currencies detected

```
Warning: multiple currency values detected in currency column: ['INR', 'USD', ...]
```

**Solution**: This is informational. The system handles mixed currencies by stripping symbols. For accurate reporting, consider filtering to a single currency or adding currency conversion.

### Issue: Missing columns

**Solution**: The schema detection is flexible. As long as your CSV has date, price, and quantity-like columns, the system will auto-detect them. Use `detect_schema(df)` to see what was found.

## Examples

### Quick Start with Sample Data

```python
from ecommerce_analysis import load_data, preprocess, visualize_all

# Load and process
df = load_data("data/Amazon Sale Report.csv")
df = preprocess(df)

# Generate all visualizations
output_folder = visualize_all(df)
print(f"Figures saved to: {output_folder}")
```

### Custom Analysis

```python
from ecommerce_analysis import analyze_sales_by_category, sales_trends

# Category analysis
category_revenue = analyze_sales_by_category(df)
print(category_revenue.head(10))

# Monthly trends
monthly = sales_trends(df, freq="M")
print(monthly)
```

## Dependencies

Core libraries:
- `pandas`: Data manipulation and analysis
- `numpy`: Numerical operations
- `matplotlib`: Plotting and visualization
- `seaborn`: Statistical visualizations
- `streamlit`: Interactive web dashboard

## Contributing

This is a thesis research project. For questions or contributions, please open an issue.

## License

This project is provided for educational and research purposes.

## Author

Created as part of a thesis research project on e-commerce data analysis.

## Acknowledgments

- Streamlit for the excellent dashboard framework
- pandas and matplotlib communities for robust data tools

# E-commerce Data Analysis Dashboard

A Python-based e-commerce sales data analysis tool with an interactive Streamlit dashboard for visualizing sales trends, category performance, country distribution, and generating automated reports.

## Features

- 📊 **Interactive Dashboard**: Streamlit-powered web interface with drag-and-drop CSV upload
- 📈 **Sales Analysis**: Revenue trends, category breakdowns, and top products
- 🌍 **Geographic Analysis**: Sales distribution by country with percentage breakdowns
- 📉 **Statistical Insights**: Revenue distribution histograms with mean/median indicators
- 🔍 **Correlation Analysis**: Scatter plots with regression lines (Revenue vs Price/Quantity)
- 🔄 **Automatic Data Preprocessing**: Smart schema detection and data cleaning
- 💰 **Multi-Currency Support**: Handles multiple currency formats (INR, USD, EUR, GBP, etc.)
- 📅 **Flexible Date Parsing**: Robust date parsing with automatic format detection
- 🎨 **Export-Ready Visualizations**: High-quality PNG exports (300 DPI) with metadata
- 📋 **Order Analytics**: Order aggregation and Average Order Value (AOV) calculation
- 📊 **Smart Number Formatting**: Human-readable K/M/B suffixes for large numbers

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

2. Create a data directory for your CSV files:
```bash
mkdir data
```

3. Install required packages:
```bash
pip install pandas numpy matplotlib seaborn streamlit
```

**Note**: For running tests, you'll also need pytest:
```bash
pip install pytest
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

1. **Upload Data**: Drag and drop a CSV file or specify a file path (e.g., `data/Europe Sales Records.csv`)
2. **Configure Options**: 
   - Toggle "Drop cancelled/refunded rows"
   - Select aggregation frequency (Monthly, Weekly, Daily)
   - Adjust number of top categories to display (5-20)
   - Choose X-axis variable for scatter plot (Price or Quantity)
3. **View Insights**: Explore interactive visualizations including:
   - Revenue by category with percentages
   - Revenue trend over time
   - Scatter plot with regression line
   - Revenue distribution histogram
   - Sales by country breakdown
4. **Export Figures**: Save all visualizations to timestamped folders with manifest

### Command-Line Analysis

The `ecommerce_analysis.py` module provides core functions for data preprocessing and analysis. While it doesn't have a standalone command-line interface, you can use it programmatically in your Python scripts:

```python
from ecommerce_analysis import load_data, preprocess, analyze_sales_by_category

# Load and process data
df = load_data("data/your_sales_data.csv")
df = preprocess(df)

# Analyze
category_revenue = analyze_sales_by_category(df)
print(category_revenue)
```

For interactive analysis with visualizations, use the Streamlit dashboard (see above).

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
Warning: multiple currency/symbol tokens detected in price column sample: {'INR', 'USD', '€'}
```

The system:
- Strips currency symbols (₹, $, €, £, INR, USD, EUR, GBP, etc.)
- Coerces values to numeric format
- Reports detected currency types for transparency
- Handles mixed currencies in the same dataset

**Note**: All revenues are treated in their original currency units. For accurate cross-currency comparison, apply conversion rates before analysis.

### Number Formatting

The dashboard uses human-readable number formatting for better readability:
- **1,200** → `1.2K`
- **5,200,000** → `5.2M`
- **3,100,000,000** → `3.1B`

This format is used in:
- Category bar chart annotations
- Country bar chart annotations
- Axis labels on all plots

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
├── tests/
│   └── test_preprocess_basic.py  # Unit tests for preprocessing
├── data/                       # Place your CSV files here (create this folder)
├── figures/                    # Generated visualizations (auto-created, gitignored)
├── .gitignore                  # Git ignore rules
├── .history/                   # VSCode history (gitignored)
└── README.md                   # This file
```

**Note**: The `data/` directory must be created manually. Place your CSV files there for analysis.

## Data Requirements

Your CSV file should contain columns similar to:

- **Date/Order Date**: Transaction date (various formats supported, e.g., 'DD/MM/YYYY', 'YYYY-MM-DD')
- **Amount/Price/Unit Price**: Price per item (supports currency symbols like ₹, $, €, £)
- **Qty/Quantity/Units Sold**: Number of items
- **Order ID**: Unique order identifier
- **Category/Item Type**: Product category
- **Status**: Order status (Shipped, Cancelled, Refunded, etc.)
- **Product**: Product name/SKU
- **Country** (optional): Country where the order was placed

The system uses intelligent schema detection, so exact column names may vary. The preprocessor will automatically map common variations.

### Supported Data Formats

- **Currencies**: INR, USD, EUR, GBP (symbols: ₹, $, €, £)
- **Date formats**: ISO (YYYY-MM-DD), European (DD/MM/YYYY), US (MM/DD/YYYY)
- **Price formats**: With or without commas, currency symbols, or currency codes

### Example Datasets

The code includes examples for:
- Amazon Sale Report format
- Europe Sales Records format

## Analysis Outputs

### Dashboard Metrics

The dashboard displays key performance indicators:

- **Total Sales**: Aggregate revenue across all orders
- **Unique Orders**: Number of distinct orders (requires Order ID column)
- **Average Order Value (AOV)**: Mean revenue per order
- **Total Units**: Total quantity of items sold
- **Mean/Median Revenue**: Statistical measures displayed on distribution chart

### Visualizations

The dashboard generates the following visualizations:

1. **Revenue by Category**: Horizontal bar chart showing top N categories with revenue percentages
   - Sized at 800x400px for better readability
   - Values displayed in K/M/B format (e.g., 5.2M = 5.2 million)
   - Shows both absolute values and percentages

2. **Revenue Trend**: Time series line chart with configurable aggregation
   - Supports daily, weekly, and monthly aggregation
   - Sized at 600x400px

3. **Scatter Plot**: Revenue vs Price or Quantity with regression line
   - Interactive X-axis selection
   - Shows correlation between variables
   - Red regression line for trend visualization

4. **Revenue Distribution**: Histogram with KDE curve
   - Displays mean and median lines
   - Shows statistical distribution of order revenues

5. **Sales by Country**: Horizontal bar chart of revenue by country
   - Dynamic height based on number of countries
   - Percentage and absolute value annotations
   - Optimized spacing to prevent label overlap

6. **Top Categories Table**: Data table showing top 5 categories by revenue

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

Dashboard figures are sized for optimal viewing:
- **Category bars**: 800x400 pixels (wider for better label visibility)
- **Time series and scatter plots**: 600x400 pixels
- **Country bars**: Dynamic height based on number of countries (0.22 inch per country)

Exported figures use:
- **DPI**: 300 (print quality)
- **Format**: PNG with tight bounding boxes
- **Color schemes**: Viridis palette for color-blind accessibility
- **Number formatting**: K/M/B suffixes for readability (1.2K, 5.2M, 3.1B)

## Testing

Run unit tests with pytest:

```bash
python -m pytest tests/ -v
```

Or run individual test files directly:

```bash
python tests/test_preprocess_basic.py
```

**Current Test Coverage:**
- Schema detection for common column names
- Revenue computation from price and quantity
- Handling of cancelled/refunded orders
- Default quantity behavior

**Note**: Tests require `pandas` and `pytest` to be installed.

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

**Solution**: This is informational. The system handles mixed currencies by stripping symbols and preserving numeric values. For accurate cross-currency reporting, consider:
- Filtering to a single currency before analysis, or
- Converting all values to a common currency using exchange rates

**Current behavior**: All revenues are treated as numeric values in their original currency units.

### Issue: Missing columns

**Solution**: The schema detection is flexible. As long as your CSV has date, price, and quantity-like columns, the system will auto-detect them. Use `detect_schema(df)` to see what was found.

## Examples

### Quick Start with Sample Data

```python
from ecommerce_analysis import load_data, preprocess, detect_schema, visualize_all
import matplotlib.pyplot as plt
import seaborn as sns

# Load and process
df = load_data("data/Europe Sales Records.csv")  # or your CSV file
schema = detect_schema(df)
df = preprocess(df, schema=schema, drop_cancelled=True)

# Create your visualizations
fig1, ax1 = plt.subplots(figsize=(8, 4))
# ... create your plots ...

# Export with your figures
figures_to_export = [(fig1, "my_plot_name")]
output_folder = visualize_all(df, figures=figures_to_export)
print(f"Figures saved to: {output_folder}")
```

**Note**: The `visualize_all` function requires you to pass pre-created matplotlib Figure objects. It will save them as PNG files with a manifest.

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

Core libraries required:
- `pandas>=1.0`: Data manipulation and analysis
- `numpy>=1.18`: Numerical operations
- `matplotlib>=3.0`: Plotting and visualization
- `seaborn>=0.11`: Statistical visualizations
- `streamlit>=1.0`: Interactive web dashboard

Development/Testing:
- `pytest>=6.0`: Unit testing framework

**Installation**: There is currently no `requirements.txt` file. Install dependencies manually using pip as shown in the Setup section above.

## Contributing

This is a thesis research project on e-commerce data analysis. The dashboard has been developed to provide comprehensive insights into sales data through multiple visualization types.

### Recent Enhancements

- Added revenue distribution histogram with statistical indicators
- Implemented country-based sales analysis
- Added interactive scatter plots with regression analysis
- Improved number formatting with K/M/B suffixes
- Dynamic figure sizing based on data dimensions
- Enhanced color schemes for better accessibility

For questions, bug reports, or feature suggestions, please open an issue on GitHub.

## License

This project is provided for educational and research purposes.

## Author

Created as part of a thesis research project on e-commerce data analysis.

## Acknowledgments

- Streamlit for the excellent dashboard framework
- pandas and matplotlib communities for robust data tools

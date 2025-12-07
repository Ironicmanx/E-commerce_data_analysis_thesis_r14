import os
from typing import Optional
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import hashlib
import json
from datetime import datetime
import re
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

sns.set(style="whitegrid")
plt.rcParams["figure.figsize"] = (10, 6)

# Global regex patterns for reusability and performance
REGEX_NON_NUMERIC = re.compile(r"[^\d\.\-]")
REGEX_CURRENCY_TOKEN = re.compile(r"[^\d\.\,\s]+")
REGEX_LETTER_CODE = re.compile(r"\b([A-Za-z]{2,4})\b")
REGEX_SYMBOL = re.compile(r"([^\d\.\,\-\s])")
REGEX_WHITESPACE = re.compile(r"\s+")

# Default category mapping (empty by default). Projects can set this to collapse synonyms.
DEFAULT_CATEGORY_MAP = {}

# Performance thresholds
NUMPY_CORRELATION_THRESHOLD = 10000  # Use numpy.corrcoef for datasets smaller than this

def load_data(
    filepath: Optional[str] = None,
    dtype: Optional[dict] = None,
    chunksize: Optional[int] = None
) -> pd.DataFrame:
    """
    Load CSV data with optimized settings.
    
    Args:
        filepath: Path to CSV file. If None, searches in data/ directory.
        dtype: Optional dict specifying column data types for faster loading.
        chunksize: Optional int for chunked reading. If provided, returns iterator.
        
    Returns:
        pd.DataFrame or iterator of DataFrames if chunksize is specified.
        
    Raises:
        FileNotFoundError: If CSV file is not found.
    """
    if filepath is None:
        d = "data"
        if os.path.isdir(d):
            csvs = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".csv")]
            if csvs:
                filepath = csvs[0]
                logger.info(f"Auto-selected CSV file: {filepath}")
    
    if filepath is None or not os.path.exists(filepath):
        logger.error(f"CSV file not found: {filepath}")
        raise FileNotFoundError(f"CSV not found. Provide path to file.")
    
    try:
        logger.info(f"Loading data from {filepath}")
        df = pd.read_csv(filepath, dtype=dtype, chunksize=chunksize, low_memory=False)
        if chunksize is None:
            logger.info(f"Successfully loaded {len(df)} rows with {len(df.columns)} columns")
        return df
    except Exception as e:
        logger.error(f"Error loading CSV file: {e}")
        raise

def _clean_numeric_series(s: pd.Series) -> pd.Series:
    """
    Clean numeric series by stripping non-numeric characters and converting to float.
    
    Uses optimized pandas.to_numeric for better performance.
    
    Args:
        s: Input pandas Series with potentially mixed types.
        
    Returns:
        pd.Series with cleaned numeric values (NaN for invalid entries).
    """
    # Use vectorized string operations and pandas.to_numeric for efficiency
    s2 = s.fillna("").astype(str).str.replace(REGEX_NON_NUMERIC, "", regex=True)
    s2 = s2.replace("", np.nan)
    return pd.to_numeric(s2, errors="coerce")

def _detect_currency_symbols(df: pd.DataFrame, col: str) -> set:
    """
    Detect currency symbols in a price-like column.
    
    Optimized to process unique values first to reduce computation.
    
    Args:
        df: Input DataFrame.
        col: Column name containing price data.
        
    Returns:
        Set of detected non-digit tokens (currency hints).
    """
    # Process unique values first for better performance
    unique_vals = df[col].astype(str).head(200).unique()
    tokens = set()
    
    for v in unique_vals:
        for m in REGEX_CURRENCY_TOKEN.findall(str(v)):
            tokens.add(m)
            if len(tokens) >= 5:
                break
        if len(tokens) >= 5:
            break
    
    return tokens

def _extract_currency_token_per_row(series: pd.Series) -> pd.Series:
    """
    Extract currency token from price-like strings.
    
    Optimized with vectorized operations and unique value processing.
    
    Args:
        series: Input pandas Series with price strings.
        
    Returns:
        pd.Series with currency tokens (ISO codes or symbols) or 'UNKNOWN'.
    """
    sym_map = {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
    
    # Process unique values first to avoid redundant computation
    unique_values = series.fillna("").astype(str).unique()
    value_to_token = {}
    
    for v in unique_values:
        # First look for explicit letter codes (USD, INR, EUR, etc.)
        m_code = REGEX_LETTER_CODE.search(v)
        if m_code:
            value_to_token[v] = m_code.group(1).upper()
            continue
        
        # Then for symbol adjacent to digits
        m_sym = REGEX_SYMBOL.search(v)
        if m_sym:
            token = m_sym.group(1)
            value_to_token[v] = sym_map.get(token, token)
            continue
        
        value_to_token[v] = "UNKNOWN"
    
    # Map the tokens back to the original series
    return series.fillna("").astype(str).map(value_to_token)

# (removed per-row currency extraction) Keep only the simple token detector above.


def normalize_categories(
    df: pd.DataFrame,
    col: str = "Category",
    mapping: dict = None,
    title_case: bool = True
) -> pd.DataFrame:
    """
    Normalize category strings with optional mapping to merge synonyms.
    
    Args:
        df: Input DataFrame.
        col: Column name containing categories.
        mapping: Optional dict mapping lowercase category names to standardized values.
        title_case: If True, convert to Title Case (default True).
        
    Returns:
        pd.DataFrame with normalized categories.
    """
    if col not in df.columns:
        return df
    
    # Convert to string first if it's categorical
    if df[col].dtype.name == "category":
        s = df[col].astype(str)
    else:
        s = df[col]
    
    s = s.fillna("").astype(str).str.strip().str.replace(REGEX_WHITESPACE, " ", regex=True).str.lower()
    
    # Build effective mapping (module default + user-supplied overrides)
    effective = DEFAULT_CATEGORY_MAP.copy()
    if mapping:
        effective.update({k.lower(): v for k, v in mapping.items()})
    s = s.replace(effective)
    
    if title_case:
        df[col] = s.str.title().replace({"": np.nan})
    else:
        df[col] = s.replace({"": np.nan})
    
    # Convert to category dtype for better performance
    df[col] = df[col].astype("category")
    
    return df

def compute_order_aggregates(df: pd.DataFrame, order_col: str = "OrderID") -> pd.DataFrame:
    """
    Collapse line-items to per-order aggregates and compute AOV.
    
    Args:
        df: Input DataFrame with order line items.
        order_col: Column name for order IDs.
        
    Returns:
        pd.DataFrame with OrderID, OrderRevenue, OrderQuantity, NItems, AOV.
    """
    if order_col not in df.columns:
        return pd.DataFrame()
    
    agg_dict = {
        "OrderRevenue": pd.NamedAgg(column="Revenue", aggfunc="sum"),
        "OrderQuantity": pd.NamedAgg(column="Quantity", aggfunc="sum"),
    }
    if "Product" in df.columns:
        agg_dict["NItems"] = pd.NamedAgg(column="Product", aggfunc="nunique")
    
    grp = df.groupby(order_col).agg(**agg_dict).reset_index()
    grp["AOV"] = grp["OrderRevenue"]
    return grp

def detect_schema(df: pd.DataFrame) -> dict:
    """
    Detect schema mapping for common columns in DataFrame.
    
    Args:
        df: Input DataFrame.
        
    Returns:
        dict with keys: date, price, qty, order_id, category, status, currency.
        Values may be None if column not found.
    """
    cols = {c.lower(): c for c in df.columns}
    
    def find(*tokens):
        for t in tokens:
            for k, orig in cols.items():
                if t in k:
                    return orig
        return None
    
    # Prefer explicit/order-id-like names before generic 'order' (avoid matching 'order date')
    def find_orderid():
        candidates = ["order id", "orderid", "order number", "ordernumber", "order_no", "orderno"]
        for t in candidates:
            v = find(t)
            if v:
                return v
        # Fallback to 'order' only when it is not a date column name
        fallback = find("order")
        if fallback and "date" not in fallback.lower():
            return fallback
        return None

    return {
        "date": "Date" if "date" in cols else find("order date", "date"),
        "price": "Amount" if "amount" in cols else find("price", "amount", "unit price", "total"),
        "qty": "Qty" if "qty" in cols else find("qty", "quantity", "units", "units sold"),
        "order_id": find_orderid(),
        "category": find("category", "cat", "item type"),
        "status": find("status"),
        "currency": find("currency"),
    }

def preprocess(
    df: pd.DataFrame,
    schema: dict = None,
    drop_cancelled: bool = True,
    fill_price_zero: bool = True,
    qty_default: int = 1
) -> pd.DataFrame:
    """
    Preprocess data with schema detection, cleaning, and transformation.
    
    Args:
        df: Input DataFrame.
        schema: Optional mapping returned by detect_schema() to override auto-detection.
        drop_cancelled: If True, remove rows matching cancel/refund keywords in status col.
        fill_price_zero: If True, fill missing parsed Price with 0.0 (else keep NaN).
        qty_default: Default quantity when qty column missing.
        
    Returns:
        pd.DataFrame with preprocessed and cleaned data.
    """
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    schema = schema or detect_schema(df)
    
    # --- LIGHTWEIGHT ALIASES: recognize common alternate column names (Europe Sales dataset)
    # prefer explicit well-known columns when schema failed to find them
    if not schema.get("price") and "Unit Price" in df.columns:
        schema["price"] = "Unit Price"
    if not schema.get("qty") and "Units Sold" in df.columns:
        schema["qty"] = "Units Sold"
    if not schema.get("date") and "Order Date" in df.columns:
        schema["date"] = "Order Date"
    if not schema.get("order_id") and "Order ID" in df.columns:
        schema["order_id"] = "Order ID"
    if not schema.get("category") and "Item Type" in df.columns:
        schema["category"] = "Item Type"
    
    # if file already contains a total/revenue column, prefer that for Revenue (best-effort)
    use_total_revenue = "Total Revenue" in df.columns

    # use schema values or fallbacks
    date_col = schema.get("date")
    price_col = schema.get("price")
    qty_col = schema.get("qty")
    status_col = schema.get("status")
    
    # Drop cancelled/refunded rows if requested
    if drop_cancelled and status_col:
        initial_count = len(df)
        cancel_mask = df[status_col].astype(str).str.lower().str.contains(
            'cancel|refund', regex=True, na=False
        )
        df = df[~cancel_mask].copy()
        dropped_count = initial_count - len(df)
        if dropped_count > 0:
            logger.info(f"Dropped {dropped_count} cancelled/refunded rows")

    # parse OrderDate with heuristics (try infer, then dayfirst if many fail)
    if date_col:
        parsed = pd.to_datetime(df[date_col], errors="coerce")
        na_frac = parsed.isna().mean()
        if na_frac > 0.25:
            # try dayfirst as fallback
            parsed2 = pd.to_datetime(df[date_col], errors="coerce", dayfirst=True)
            if parsed2.isna().mean() < na_frac:
                parsed = parsed2
        df["OrderDate"] = parsed
        # if still many unparsable, log a small sample to help manual inspection
        if df["OrderDate"].isna().mean() > 0.1:
            sample_bad = df.loc[df["OrderDate"].isna(), date_col].astype(str).head(10).tolist()
            logger.warning(f"Many OrderDate values could not be parsed. Sample: {sample_bad}")
    else:
        df["OrderDate"] = pd.NaT

    # ---- numeric cleaning for Price and Quantity with currency detection ----
    if price_col:
        # detect currency tokens (best-effort)
        tokens = _detect_currency_symbols(df, price_col)
        # if there is explicit currency column, include it in the token sample
        if "currency" in (c.lower() for c in df.columns):
            cur_col = next(c for c in df.columns if c.lower() == "currency")
            unique_currencies = df[cur_col].dropna().astype(str).unique().tolist()
            if len(unique_currencies) > 1:
                logger.warning(f"Multiple currency values detected: {unique_currencies[:5]}")
            else:
                if unique_currencies:
                    tokens.add(unique_currencies[0])
        if len(tokens) > 1:
            logger.warning(f"Multiple currency/symbol tokens detected in price column: {tokens}")
        # coerce cleaned numeric (do not fill with zeros here; leave NaN if missing)
        df["Price"] = _clean_numeric_series(df[price_col]).fillna(0.0)
    else:
        df["Price"] = 0.0

    if qty_col:
        df["Quantity"] = _clean_numeric_series(df[qty_col]).fillna(0).astype(int, errors="ignore")
    else:
        # default quantity to 1 if missing (assume aggregated rows)
        df["Quantity"] = 1

    # If dataset provides a precomputed Total Revenue column, coerce & prefer it.
    if use_total_revenue:
        df["Revenue"] = pd.to_numeric(df["Total Revenue"].astype(str).str.replace(",", ""), errors="coerce").fillna(0.0)
    # ensure Category populated from Item Type when needed
    if "Category" not in df.columns and "Item Type" in df.columns:
        df["Category"] = df["Item Type"].astype(str)
    # set a simple base_currency hint when only one real currency present
    try:
        cur_counts = df.attrs.get("currency_summary", {})
        real = [c for c in cur_counts.keys() if c and c.upper() != "UNKNOWN"]
        if len(real) == 1:
            df.attrs["base_currency"] = real[0]
    except Exception:
        pass

    # canonical other mappings (product/category/order/customer)
    def map_col(key_tokens):
        return next((c for c in df.columns if any(t in c.lower() for t in key_tokens)), None)
    
    prod_col = map_col(["product", "item", "title", "style", "asin"])
    cat_col = map_col(["category", "cat"])
    order_col = map_col(["order id", "orderid", "order", "ordernumber"])
    cust_col = map_col(["customer", "customerid", "buyer"])
    if prod_col: 
        df["Product"] = df[prod_col].astype(str)
    if cat_col: 
        df["Category"] = df[cat_col].astype(str)  # Keep as string for now, convert later
    if order_col: 
        df["OrderID"] = df[order_col].astype(str)
    if cust_col: 
        df["CustomerID"] = df[cust_col].astype(str)

    # compute revenue if not already present / non-zero
    if "Revenue" not in df.columns or df["Revenue"].isna().all() or float(df["Revenue"].sum()) == 0.0:
        df["Revenue"] = pd.to_numeric(df.get("Price", 0), errors="coerce").fillna(0.0) * pd.to_numeric(df.get("Quantity", 0), errors="coerce").fillna(0)
    else:
        df["Revenue"] = pd.to_numeric(df["Revenue"], errors="coerce").fillna(0.0)

    # YearMonth for aggregation
    df["YearMonth"] = pd.to_datetime(df["OrderDate"], errors="coerce").dt.to_period("M").astype(str)
    # normalize categories and compute order aggregates (non-destructive)
    df = normalize_categories(df, col="Category") if "Category" in df.columns else df
    orders = compute_order_aggregates(df, order_col="OrderID") if "OrderID" in df.columns else pd.DataFrame()
    # always attach an orders_summary dict (zeros when no orders)
    if orders.empty:
        df.attrs["orders_summary"] = {"n_orders": 0, "mean_aov": 0.0}
    else:
        df.attrs["orders_summary"] = {"n_orders": int(orders.shape[0]), "mean_aov": float(orders["AOV"].mean())}
    
    logger.info(f"Preprocessing complete: {len(df)} rows, {len(df.columns)} columns")
    return df

def analyze_sales_by_category(df: pd.DataFrame) -> pd.Series:
    """
    Calculate total Revenue by Category.
    
    Optimized with category dtype for faster groupby operations.
    
    Args:
        df: Input DataFrame with Category and Revenue columns.
        
    Returns:
        pd.Series with Category index and Revenue values, sorted descending.
    """
    if "Category" not in df.columns:
        return pd.Series(dtype=float)
    
    # Ensure Category is categorical for faster groupby
    if df["Category"].dtype.name != "category":
        df = df.copy()
        df["Category"] = df["Category"].astype("category")
    
    return df.groupby("Category", observed=True)["Revenue"].sum().sort_values(ascending=False)

def sales_trends(df: pd.DataFrame, freq: str = "M") -> pd.DataFrame:
    """
    Aggregate Revenue by time frequency.
    
    Args:
        df: Input DataFrame with OrderDate and Revenue columns.
        freq: Time frequency - 'M' (month), 'W' (week), or 'D' (day).
        
    Returns:
        pd.DataFrame with OrderDate and Revenue columns.
    """
    if "OrderDate" not in df.columns:
        return pd.DataFrame(columns=["OrderDate", "Revenue"])
    
    # ensure datetime
    df = df.copy()
    df["OrderDate"] = pd.to_datetime(df["OrderDate"], errors="coerce")
    df = df.dropna(subset=["OrderDate"])
    if df.empty:
        return pd.DataFrame(columns=["OrderDate", "Revenue"])
    
    # allow simple aliases and prefer month-end alias 'ME' to avoid future warnings
    freq_map = {"M": "ME", "ME": "ME", "MS": "MS", "W": "W", "D": "D"}
    freq_key = freq_map.get(freq, freq)
    ts = df.set_index("OrderDate").sort_index().resample(freq_key)["Revenue"].sum().reset_index()
    ts["Revenue"] = ts["Revenue"].fillna(0.0)
    return ts

def top_products(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """
    Get top N products by Revenue.
    
    Optimized with category dtype for faster groupby operations.
    
    Args:
        df: Input DataFrame with Product and Revenue columns.
        n: Number of top products to return.
        
    Returns:
        pd.DataFrame with Product and Revenue columns.
    """
    if "Product" not in df.columns:
        return pd.DataFrame(columns=["Product","Revenue"])
    
    # Ensure Product is categorical for faster groupby
    if df["Product"].dtype.name != "category":
        df = df.copy()
        df["Product"] = df["Product"].astype("category")
    
    return df.groupby("Product", observed=True)["Revenue"].sum().sort_values(ascending=False).head(n).reset_index()

def compute_correlations(df: pd.DataFrame, use_numpy: bool = False) -> pd.DataFrame:
    """
    Compute correlation matrix for numeric columns.
    
    Args:
        df: Input DataFrame with numeric columns.
        use_numpy: If True, use numpy.corrcoef for smaller subsets (faster).
        
    Returns:
        pd.DataFrame correlation matrix for Price, Quantity, Revenue.
    """
    cols = [c for c in ["Price","Quantity","Revenue"] if c in df.columns]
    
    if not cols:
        return pd.DataFrame()
    
    # Use numpy for better performance on smaller subsets
    if use_numpy and len(cols) <= 3 and len(df) < NUMPY_CORRELATION_THRESHOLD:
        data = df[cols].dropna().values
        if len(data) > 0:
            corr_matrix = np.corrcoef(data.T)
            return pd.DataFrame(corr_matrix, index=cols, columns=cols)
    
    return df[cols].corr()

def _compute_dataset_id(df: pd.DataFrame) -> str:
    """
    Compute a short stable ID for the dataset based on simple stats.
    
    Args:
        df: Input DataFrame.
        
    Returns:
        str: 8-character hash ID.
    """
    m = hashlib.sha1()
    # use lightweight deterministic summary (fast, stable)
    try:
        nrows = int(len(df))
        cols = ",".join(sorted(list(df.columns)))
        rev_sum = float(df["Revenue"].sum()) if "Revenue" in df.columns else 0.0
        od_min = pd.to_datetime(df.get("OrderDate")).dropna().min()
        od_max = pd.to_datetime(df.get("OrderDate")).dropna().max()
        parts = f"rows={nrows}|cols={cols}|rev={rev_sum:.2f}|odmin={od_min}|odmax={od_max}"
    except Exception:
        parts = str(df.shape)
    m.update(parts.encode("utf-8"))
    return m.hexdigest()[:8]

def _make_output_folder(root: str = "figures", df: pd.DataFrame = None) -> str:
    """
    Create timestamped folder under root using dataset ID.
    
    Args:
        root: Root directory for output.
        df: Optional DataFrame to compute ID from.
        
    Returns:
        str: Path to created output folder.
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dsid = _compute_dataset_id(df) if df is not None else "noid"
    out = os.path.join(root, f"{ts}_{dsid}")
    os.makedirs(out, exist_ok=True)
    return out


def visualize_all(
    df: pd.DataFrame,
    out: str = "figures",
    figures: Optional[list] = None,
    downsample: Optional[int] = None
) -> str:
    """
    Save provided matplotlib.Figure objects and write a manifest.
    
    Args:
        df: Input DataFrame for metadata.
        out: Output directory root.
        figures: List of (matplotlib.Figure, basename) tuples.
        downsample: Optional int to downsample large datasets before plotting.
        
    Returns:
        str: Path to output folder.
        
    Note:
        This function no longer generates plots itself; callers must pass the figures
        they want saved. This keeps responsibilities clear (UI creates plots, library saves them).
    """
    if not figures:
        raise ValueError("visualize_all requires 'figures' (list of (Figure, basename)). "
                         "If you want auto-generated plots, create them in the caller and pass them here.")

    # Apply downsampling if requested for large datasets
    if downsample and len(df) > downsample:
        logger.info(f"Downsampling dataset from {len(df)} to {downsample} rows for visualization")
        df = df.sample(n=downsample, random_state=42)

    root_out = out
    out = _make_output_folder(root_out, df)
    os.makedirs(out, exist_ok=True)

    saved_files = []
    for fig, name in figures:
        try:
            path = os.path.join(out, f"{name}.png")
            fig.savefig(path, dpi=300, bbox_inches="tight")
            saved_files.append(os.path.basename(path))
            plt.close(fig)
        except Exception as e:
            logger.error(f"Failed to save figure {name}: {e}")

    manifest = {
        "created_at": datetime.now().isoformat(),
        "dataset_id": _compute_dataset_id(df),
        "rows": int(len(df)),
        "columns": list(df.columns),
        "orders_summary": df.attrs.get("orders_summary"),
        "saved_files": saved_files,
        "provided_figures": [n for _, n in figures],
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)

    # lightweight text summary
    try:
        with open(os.path.join(out, "summary.txt"), "w", encoding="utf-8") as fh:
            for k, v in manifest.items():
                fh.write(f"{k}: {v}\n")
    except Exception:
        pass

    logger.info(f"Figures and manifest written to {out}")
    return out

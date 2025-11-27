import os # path operations
from typing import Optional # type hints
import pandas as pd # data handling
import numpy as np # numeric operations
import matplotlib.pyplot as plt # plotting figures
import seaborn as sns # enhanced plotting
import hashlib # hashing for dataset id
import json # manifest writing
from datetime import datetime # timestamping
import re

sns.set(style="whitegrid")
plt.rcParams["figure.figsize"] = (10, 6)

# Countries that use the euro (EUR) — conservative list covering common sovereign states
# If your dataset uses slightly different country names (e.g. 'Czech Republic' vs 'Czechia'),
# either update this list or use the `filter_to_euro.py` script which can be adjusted.
EURO_COUNTRIES = {
    "Austria", "Belgium", "Cyprus", "Estonia", "Finland", "France", "Germany",
    "Greece", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta",
    "Netherlands", "Portugal", "Slovakia", "Slovenia", "Spain",
    # microstates / special cases commonly recorded as country names
    "Andorra", "Monaco", "San Marino", "Vatican City"
}


def countries_using_euro() -> set:
    """Return the set of country names considered to use the euro in this project."""
    return set(EURO_COUNTRIES)

def load_data(filepath: Optional[str] = None) -> pd.DataFrame: # first things first, load data from CSV and return DataFrame
    """Load CSV. If no path provided, pick the first CSV in data/ or prompt."""
    if filepath is None:
        d = "data"
        if os.path.isdir(d):
            csvs = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".csv")]
            if csvs:
                filepath = csvs[0]
    if filepath is None or not os.path.exists(filepath):
        raise FileNotFoundError(f"CSV not found. Provide path to file.")
    # avoid dtype chunking warnings
    return pd.read_csv(filepath, low_memory=False)

def _clean_numeric_series(s: pd.Series) -> pd.Series: # clean numeric series by stripping non-numeric chars except . and -
    """Strip non-numeric characters (except . and -) and coerce to float/NaN."""
    s2 = s.fillna("").astype(str).str.replace(r"[^\d\.\-]", "", regex=True)
    s2 = s2.replace("", np.nan)
    return pd.to_numeric(s2, errors="coerce")

def _detect_currency_symbols(df: pd.DataFrame, col: str) -> set:    # detect currency symbols in a price-like column
    """Return a small set of detected non-digit tokens (currency hints) from a sample of the column."""
    vals = df[col].astype(str).head(200)
    tokens = set()
    for v in vals:
        for m in re.findall(r"[^\d\.\,\s]+", str(v)):
            tokens.add(m)
            if len(tokens) >= 5:
                break
        if len(tokens) >= 5:
            break
    return tokens

def _extract_currency_token_per_row(series: pd.Series) -> pd.Series:
    """Best-effort per-row currency token extraction from a price-like string.
    Returns short token (ISO-like code or symbol) or 'UNKNOWN'."""
    sym_map = {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
    out = []
    for v in series.fillna("").astype(str):
        # first look for explicit letter codes (USD, INR, EUR, etc.)
        m_code = re.search(r"\b([A-Za-z]{2,4})\b", v)
        if m_code:
            out.append(m_code.group(1).upper())
            continue
        # then for symbol adjacent to digits
        m_sym = re.search(r"([^\d\.\,\-\s])", v)
        if m_sym:
            token = m_sym.group(1)
            out.append(sym_map.get(token, token))
            continue
        out.append("UNKNOWN")
    return pd.Series(out, index=series.index)

def normalize_categories(df: pd.DataFrame, col: str = "Category", mapping: dict = None, title_case: bool = True) -> pd.DataFrame: # now that we have categories, normalize them
    """Normalize category strings: strip, collapse spaces, lowercase.
    Apply optional mapping (keys should be lowercase) to merge synonyms.
    title_case: if True, convert to Title Case at the end (default True).
    """
    if col not in df.columns:
        return df
    s = df[col].fillna("").astype(str).str.strip().str.replace(r"\s+", " ", regex=True).str.lower()
    # build effective mapping (module default + user-supplied overrides)
    effective = DEFAULT_CATEGORY_MAP.copy()
    if mapping:
        effective.update({k.lower(): v for k, v in mapping.items()})
    s = s.replace(effective)
    if title_case:
        df[col] = s.str.title().replace({"": np.nan})
    else:
        df[col] = s.replace({"": np.nan})
    return df

def compute_order_aggregates(df: pd.DataFrame, order_col: str = "OrderID") -> pd.DataFrame: # then compute per-order aggregates
    """Collapse line-items to per-order aggregates and compute AOV.
    Returns DataFrame with OrderID, OrderRevenue, OrderQuantity, NItems, AOV.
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

def detect_schema(df: pd.DataFrame) -> dict:    # detect schema mapping for common columns
    """Return a canonical mapping for common columns found in df.
    Keys: date, price, qty, order_id, category, status, currency (values may be None).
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
        # fallback to 'order' only when it is not a date column name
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
    qty_default: int = 1,
    filter_euro: bool = False,
) -> pd.DataFrame:    # preprocess data according to schema and options
    """Preprocess with optional explicit schema and small options to control behavior.
    - schema: mapping returned by detect_schema() to override auto-detection.
    - drop_cancelled: if True, remove rows matching cancel/refund keywords in status col.
    - fill_price_zero: if True, fill missing parsed Price with 0.0 (else keep NaN).
    - qty_default: default quantity when qty column missing.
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
        # if still many unparsable, print a small sample to help manual inspection
        if df["OrderDate"].isna().mean() > 0.1:
            sample_bad = df.loc[df["OrderDate"].isna(), date_col].astype(str).head(10).tolist()
            print("Warning: many OrderDate values could not be parsed. Sample unparsable strings:", sample_bad)
    else:
        df["OrderDate"] = pd.NaT

    # ---- numeric cleaning for Price and Quantity with currency detection ----
    if price_col:
        # detect currency tokens and per-row token (best-effort)
        sample_tokens = _detect_currency_symbols(df, price_col)
        # prefer explicit currency column per-row if present
        if "currency" in (c.lower() for c in df.columns):
            cur_col = next(c for c in df.columns if c.lower() == "currency")
            df["Currency"] = df[cur_col].astype(str).replace({"": "UNKNOWN"}).fillna("UNKNOWN")
        else:
            # try per-row extraction from the price string
            df["Currency"] = _extract_currency_token_per_row(df[price_col])
        # attach a summary
        df.attrs["currency_summary"] = df["Currency"].fillna("UNKNOWN").value_counts().to_dict()
        # coerce cleaned numeric, keep NaN unless caller asked to fill zeros
        parsed_price = _clean_numeric_series(df[price_col])
        if fill_price_zero:
            filled_mask = parsed_price.isna()
            df["Price"] = parsed_price.fillna(0.0)
            # record how many were filled
            df.attrs["price_filled_zero_count"] = int(filled_mask.sum())
        else:
            df["Price"] = parsed_price
        # warn if multiple currency tokens detected in sample
        if len(sample_tokens) > 1:
            print("Warning: multiple currency/symbol tokens detected in price column sample:", sample_tokens)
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
    def map_col(key_tokens): # map column based on key tokens
        return next((c for c in df.columns if any(t in c.lower() for t in key_tokens)), None)
    prod_col = map_col(["product", "item", "title", "style", "asin"])
    cat_col = map_col(["category", "cat"])
    order_col = map_col(["order id", "orderid", "order", "ordernumber"])
    cust_col = map_col(["customer", "customerid", "buyer"])
    if prod_col: df["Product"] = df[prod_col].astype(str)
    if cat_col: df["Category"] = df[cat_col].astype(str)
    if order_col: df["OrderID"] = df[order_col].astype(str)
    if cust_col: df["CustomerID"] = df[cust_col].astype(str)

    # compute revenue if not already present / non-zero
    if "Revenue" not in df.columns or df["Revenue"].isna().all() or float(df["Revenue"].sum()) == 0.0:
        df["Revenue"] = pd.to_numeric(df.get("Price", 0), errors="coerce").fillna(0.0) * pd.to_numeric(df.get("Quantity", 0), errors="coerce").fillna(0)
    else:
        df["Revenue"] = pd.to_numeric(df["Revenue"], errors="coerce").fillna(0.0)

    # optional: filter dataset to only countries that use the euro
    if filter_euro:
        country_col = None
        # prefer canonical 'Country' column name if present, else try common alternatives
        for cand in ("Country", "country", "COUNTRY"):
            if cand in df.columns:
                country_col = cand
                break
        if country_col is None:
            # attempt case-insensitive match
            for c in df.columns:
                if c.strip().lower() == "country":
                    country_col = c
                    break
        if country_col is None:
            print("filter_euro requested but no Country column found; skipping filter.")
        else:
            keep = set(countries_using_euro())
            before = len(df)
            df = df[df[country_col].astype(str).isin(keep)].reset_index(drop=True)
            after = len(df)
            print(f"filter_euro: kept {after} of {before} rows (countries using euro)")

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
    return df

def analyze_sales_by_category(df: pd.DataFrame) -> pd.Series: # analyze sales by category
    """Total Revenue by Category."""
    if "Category" not in df.columns:
        return pd.Series(dtype=float)
    return df.groupby("Category")["Revenue"].sum().sort_values(ascending=False)

def sales_trends(df: pd.DataFrame, freq: str = "M") -> pd.DataFrame: # time series aggregation ordered by freq
    """Aggregate Revenue by time frequency: 'M','W','D'. Returns DataFrame with OrderDate and Revenue."""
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

def top_products(df: pd.DataFrame, n: int = 10) -> pd.DataFrame: # top products by revenue
    """Top N products by Revenue."""
    if "Product" not in df.columns:
        return pd.DataFrame(columns=["Product","Revenue"])
    return df.groupby("Product")["Revenue"].sum().sort_values(ascending=False).head(n).reset_index()

def compute_correlations(df: pd.DataFrame) -> pd.DataFrame: # compute correlations
    """Correlation matrix for numeric cols (Price, Quantity, Revenue)."""
    cols = [c for c in ["Price","Quantity","Revenue"] if c in df.columns]
    return df[cols].corr()

def _compute_dataset_id(df: pd.DataFrame) -> str: # compute a short stable id for the dataset (based on simple stats)
    """Compute a short stable id for the dataset (based on simple stats)."""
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

def _make_output_folder(root: str = "figures", df: pd.DataFrame = None) -> str: # make output folder with timestamp and dataset id
    """Create timestamped folder under root using dataset id. Returns path."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dsid = _compute_dataset_id(df) if df is not None else "noid"
    out = os.path.join(root, f"{ts}_{dsid}")
    os.makedirs(out, exist_ok=True)
    return out


# modify visualize_all to use timestamped folder and write a manifest
def visualize_all(df: pd.DataFrame, out: str = "figures", figures: Optional[list] = None) -> str:
    """Save provided matplotlib.Figure objects and write a manifest.

    - `figures` must be an iterable of (matplotlib.Figure, basename).
    - This function no longer generates plots itself; callers must pass the figures
      they want saved. This keeps responsibilities clear (UI creates plots, library saves them).
    """
    if not figures:
        raise ValueError("visualize_all requires 'figures' (list of (Figure, basename)). "
                         "If you want auto-generated plots, create them in the caller and pass them here.")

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
            print(f"Failed to save figure {name}: {e}")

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

    print("Figures and manifest written to", out)
    return out

import os # path operations
from typing import Optional # type hints
import pandas as pd # data handling
import numpy as np # numeric operations
import matplotlib.pyplot as plt # plotting figures
import seaborn as sns # enhanced plotting
import hashlib # hashing for dataset id
import json # manifest writing
from datetime import datetime # timestamping

sns.set(style="whitegrid")
plt.rcParams["figure.figsize"] = (10, 6)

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

def _detect_currency_symbols(df: pd.DataFrame, col: str) -> set: # detect currency symbols in a price-like column
    """Return a small set of detected non-digit tokens (currency hints) from a sample of the column."""
    vals = df[col].astype(str).head(200)
    # extract tokens that are letters or currency symbols adjacent to digits (e.g. INR, ₹, $)
    tokens = set()
    for v in vals:
        # find letter sequences or symbol characters
        for m in __import__("re").findall(r"[^\d\.\,\s]+", str(v)):
            tokens.add(m)
            if len(tokens) >= 5:
                break
        if len(tokens) >= 5:
            break
    return tokens

# small default category synonyms (can be extended/overridden by callers)
DEFAULT_CATEGORY_MAP = {"western dress": "Western Dress", "ethnic dress": "Ethnic Dress"} # example synonyms, basically useless here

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

def detect_schema(df: pd.DataFrame) -> dict: # detect schema mapping for common columns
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
    return {
        "date": "Date" if "date" in cols else find("date", "order date"),
        "price": "Amount" if "amount" in cols else find("price", "amount", "total"),
        "qty": "Qty" if "qty" in cols else find("qty", "quantity", "units"),
        "order_id": find("order id", "orderid", "order"),
        "category": find("category", "cat"),
        "status": find("status"),
        "currency": find("currency"),
    }

def preprocess(df: pd.DataFrame, schema: dict = None, drop_cancelled: bool = True, fill_price_zero: bool = True, qty_default: int = 1) -> pd.DataFrame: # preprocess data according to schema and options
    """Preprocess with optional explicit schema and small options to control behavior.
    - schema: mapping returned by detect_schema() to override auto-detection.
    - drop_cancelled: if True, remove rows matching cancel/refund keywords in status col.
    - fill_price_zero: if True, fill missing parsed Price with 0.0 (else keep NaN).
    - qty_default: default quantity when qty column missing.
    """
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    schema = schema or detect_schema(df)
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
        # detect currency tokens (best-effort)
        tokens = _detect_currency_symbols(df, price_col)
        # if there is explicit currency column, include it
        if "currency" in (c.lower() for c in df.columns):
            cur_col = next(c for c in df.columns if c.lower() == "currency")
            unique_currencies = df[cur_col].dropna().astype(str).unique().tolist()
            if len(unique_currencies) > 1:
                print("Warning: multiple currency values detected in currency column:", unique_currencies[:5])
            else:
                if unique_currencies:
                    tokens.add(unique_currencies[0])
        if len(tokens) > 1:
            print("Warning: multiple currency/symbol tokens detected in price column sample:", tokens)
        # coerce cleaned numeric (do not fill with zeros here; leave NaN if missing)
        df["Price"] = _clean_numeric_series(df[price_col]).fillna(0.0)
    else:
        df["Price"] = 0.0

    if qty_col:
        df["Quantity"] = _clean_numeric_series(df[qty_col]).fillna(0).astype(int, errors="ignore")
    else:
        # default quantity to 1 if missing (assume aggregated rows)
        df["Quantity"] = 1

    # ---- filter out cancelled/refunded/returned rows ----
    if drop_cancelled and status_col:
        mask_bad = df[status_col].astype(str).str.lower().str.contains(r"cancel|refund|returned|failed", na=False)
        n_bad = int(mask_bad.sum())
        if n_bad:
            print(f"Info: dropping {n_bad} rows with status indicating cancel/refund/return (column '{status_col}').")
        df = df.loc[~mask_bad].copy()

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

    # compute revenue (safe numeric multiplication)
    df["Revenue"] = pd.to_numeric(df.get("Price", 0), errors="coerce").fillna(0.0) * pd.to_numeric(df.get("Quantity", 0), errors="coerce").fillna(0)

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

####################################################################################### actual figure code starts here

# modify visualize_all to use timestamped folder and write a manifest
def visualize_all(df: pd.DataFrame, out="figures", figures: Optional[list] = None) -> str:
    """Save figures and manifest.

    - If `figures` is provided, it should be an iterable of (matplotlib.Figure, basename)
      and those figures will be saved into a timestamped folder.
    - If `figures` is None, fall back to the legacy behavior (generate default plots).
    """
    import matplotlib.ticker as mtick
    root_out = out
    out = _make_output_folder(root_out, df)
    os.makedirs(out, exist_ok=True)

    saved_files = []
    # If caller provided figures, save them and return
    if figures:
        for fig, name in figures:
            try:
                path = os.path.join(out, f"{name}.png")
                fig.savefig(path, dpi=300, bbox_inches="tight")
                saved_files.append(os.path.basename(path))
                plt.close(fig)
            except Exception as e:
                print(f"Failed to save figure {name}: {e}")
    else:
        # --- legacy fallback: generate the same default plots as before ---
        # (keeps backward compatibility for scripts that call visualize_all(df))
        # Category bar (annotated, formatted)
        cat = analyze_sales_by_category(df)
        if not cat.empty:
            plt.figure()
            colors = sns.color_palette("viridis", len(cat))
            y = list(cat.index)
            x = cat.values
            plt.barh(y, x, color=colors)
            plt.title("Total Revenue by Category")
            plt.xlabel("Revenue")
            plt.ylabel("Category")
            def human_format(x, pos):
                if abs(x) >= 1e6:
                    return f"{x/1e6:.1f}M"
                if abs(x) >= 1e3:
                    return f"{x/1e3:.1f}k"
                return f"{x:.0f}"
            plt.gca().xaxis.set_major_formatter(mtick.FuncFormatter(human_format))
            for i, v in enumerate(x):
                plt.gca().text(v + max(x) * 0.005, i, human_format(v, None), va="center")
            plt.tight_layout()
            path = os.path.join(out, "sales_by_category.png")
            plt.savefig(path, dpi=300, bbox_inches="tight")
            plt.close()
            saved_files.append(os.path.basename(path))

        # Trend (use sales_trends helper)
        trend = sales_trends(df, freq="M")
        if not trend.empty:
            plt.figure()
            sns.lineplot(data=trend, x="OrderDate", y="Revenue", marker="o")
            plt.title("Revenue Trend (Monthly)")
            plt.xlabel("Order Date")
            plt.ylabel("Revenue")
            plt.gca().yaxis.set_major_formatter(mtick.FuncFormatter(human_format))
            plt.tight_layout()
            path = os.path.join(out, "monthly_trend.png")
            plt.savefig(path, dpi=300, bbox_inches="tight")
            plt.close()
            saved_files.append(os.path.basename(path))

        # Correlation heatmap
        corr = compute_correlations(df)
        if not corr.empty:
            plt.figure(figsize=(6, 5))
            sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", square=True)
            plt.title("Correlation (Price, Quantity, Revenue)")
            plt.tight_layout()
            path = os.path.join(out, "correlations.png")
            plt.savefig(path, dpi=300, bbox_inches="tight")
            plt.close()
            saved_files.append(os.path.basename(path))

    # write a small manifest / metadata file
    manifest = {
        "created_at": datetime.now().isoformat(),
        "dataset_id": _compute_dataset_id(df),
        "rows": int(len(df)),
        "columns": list(df.columns),
        "orders_summary": df.attrs.get("orders_summary"),
        "saved_files": saved_files,
        "provided_figures": [n for _, n in figures] if figures else None,
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)

    # also save a short text summary
    save_summary("\n".join([f"{k}: {v}" for k, v in manifest.items()]), path=os.path.join(out, "summary.txt"))
    print("Figures and manifest written to", out)
    return out
# ...existing code...
def main(): # main function to load, preprocess, analyze, and start visualization
    try:
        df = load_data()
    except Exception as e:
        print("Error loading data:", e); return
    df = preprocess(df)
    lines = []
    lines.append(f"Shape: {df.shape}")
    lines.append("Top categories:\n" + str(analyze_sales_by_category(df).head(10)))
    lines.append("\nTop products:\n" + str(top_products(df, 10)))
    lines.append("\nMonthly sample:\n" + str(sales_trends(df, "M").head(12)))
    save_summary("\n\n".join(lines))
    visualize_all(df)
    # save cleaned CSV in main (small patch)
    clean_path = "data/cleaned_sales.csv"
    df.to_csv(clean_path, index=False)
    print("Cleaned CSV written to", clean_path)
    print("Done — summary saved and figures/ written.")

if __name__ == "__main__":
    main()

# quick_inspect (kept) — call manually when needed
def quick_inspect(filepath: Optional[str] = "data/Amazon Sale Report.csv"):
    """Print header and a few checks without executing during import/run."""
    import csv
    import pandas as _pd
    print("Quick inspect:", filepath)
    try:
        with open(filepath, newline='', encoding='utf-8', errors='ignore') as fh:
            r = csv.reader(fh)
            header = next(r)
            print("HEADER:", header)
            for i, row in enumerate(r):
                print(i+1, row[:12])
                if i >= 9:
                    break
    except Exception as e:
        print("Could not print raw sample:", e)
    try:
        df = _pd.read_csv(filepath, low_memory=False)
        print("\nColumns:", df.columns.tolist())
        # show likely price/qty/date samples
        for c in df.columns:
            if any(t in c.lower() for t in ("price", "amount", "amt", "total")):
                print(f"\nSample values for price-like column '{c}':", df[c].astype(str).head(10).tolist())
            if any(t in c.lower() for t in ("qty", "quantity", "units")):
                print(f"\nSample values for qty-like column '{c}':", df[c].astype(str).head(10).tolist())
            if "date" in c.lower():
                print(f"\nSample values for date-like column '{c}':", df[c].astype(str).head(10).tolist())
        # simple numeric check
        def _clean_count(col):
            cleaned = df[col].astype(str).str.replace(r'[^\d\.\-]', '', regex=True).replace('', np.nan)
            return int(cleaned.isna().sum())
        for col in df.columns:
            if any(t in col.lower() for t in ("price","amount","qty","quantity")):
                print(f"Non-numeric approx for {col}:", _clean_count(col), "of", len(df))
    except Exception as e:
        print("Pandas checks failed:", e)

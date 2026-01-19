"""
Streamlit dashboard (600x400 px figures) with drag-and-drop CSV upload.
Run with:
    streamlit run app.py
"""
try:
    import streamlit as st
except Exception as e:
    st = None  # Streamlit optional
    print("Warning: Streamlit not available:", e)

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os
from datetime import datetime
import calendar
from matplotlib.ticker import FuncFormatter, MaxNLocator
import matplotlib.dates as mdates
import matplotlib as mpl

# make ecommerce import errors explicit
try:
    from ecommerce_analysis import (
        load_data,
        detect_schema,
        preprocess,
        analyze_sales_by_category,
        sales_trends,
        top_products,
        visualize_all,
    )
except Exception as e:
    print("Failed to import ecommerce_analysis:", e)
    raise

sns.set(style="whitegrid")


def _setup_plot_style():
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times", "Times New Roman", "DejaVu Serif"],
        "font.size": 11,
        "axes.titlesize": 12,
        "axes.labelsize": 11,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "figure.dpi": 100,
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "grid.color": "#dddddd",
        "grid.linewidth": 0.6,
        "legend.frameon": False,
    })
    sns.set_style("whitegrid")
    sns.set_palette("viridis")


# call once on app start
_setup_plot_style()


def _fig_600x400():
    # Matplotlib figsize in inches at 100 dpi -> 600x400 px
    fig = plt.figure(figsize=(6.0, 4.0), dpi=100)
    return fig


def _human_format(num: float) -> str:
    """Format large numbers using K/M/B suffixes for readability.

    Examples:
        1200 -> '1.2K'
        5_200_000 -> '5.2M'
    """
    try:
        n = float(num)
    except Exception:
        return str(num)
    abs_n = abs(n)
    if abs_n >= 1e9:
        return f"{n/1e9:.1f}B"
    if abs_n >= 1e6:
        return f"{n/1e6:.1f}M"
    if abs_n >= 1e3:
        return f"{n/1e3:.1f}K"
    # small numbers: keep integer formatting
    if float(n).is_integer():
        return f"{int(n):,}"
    return f"{n:,.2f}"


def _apply_human_formatter(ax, axis: str = "x"):
    fmt = FuncFormatter(lambda x, pos: _human_format(x))
    if axis == "x":
        ax.xaxis.set_major_formatter(fmt)
    else:
        ax.yaxis.set_major_formatter(fmt)


def save_figure(fig, name, outdir="figures", dpi_png=300, widths_inch=(3.3, 6.9)):
    import os, json, datetime, matplotlib
    os.makedirs(outdir, exist_ok=True)
    # choose size variant labels: single/double col
    base = os.path.join(outdir, name)
    # vector (preferred)
    pdf_path = base + ".pdf"
    fig.savefig(pdf_path, bbox_inches="tight")
    # high-res raster
    png_path = base + ".png"
    fig.savefig(png_path, dpi=dpi_png, bbox_inches="tight")
    # metadata
    meta = {
        "file": name,
        "exported_at": datetime.datetime.utcnow().isoformat() + "Z",
        "dpi_png": dpi_png,
        "matplotlib_version": matplotlib.__version__,
    }
    with open(base + ".json", "w") as f:
        json.dump(meta, f, indent=2)
    return {"pdf": pdf_path, "png": png_path, "meta": base + ".json"}


_currency_formatter = FuncFormatter(lambda x, pos: f"€{x:,.0f}")


def run_streamlit():
    if st is None:
        print("Streamlit not installed. Install it with: pip install streamlit")
        return

    st.set_page_config(page_title="E-commerce Sales Dashboard", layout="wide")
    st.title("E-commerce Sales Dashboard")

    st.markdown("Upload a CSV (drag & drop supported) or enter a path. Figures sized 600x400px.")

    uploaded = st.file_uploader("Upload CSV (drag & drop)", type=["csv"], accept_multiple_files=False)

    df = None
    if uploaded is not None:
        try:
            df = pd.read_csv(uploaded)
        except Exception as e:
            st.error(f"Could not read uploaded CSV: {e}")
            return
    else:
        sample_path = st.text_input("Or provide path to CSV:", value="data/Europe Sales Records.csv")
        if sample_path and os.path.exists(sample_path):
            try:
                df = pd.read_csv(sample_path, low_memory=False)
            except Exception as e:
                st.error(f"Failed to load file: {e}")
                return
        else:
            st.info("Upload a CSV or provide a valid path to proceed.")
            return

    # Options
    opts_col1, opts_col2 = st.columns(2)
    drop_cancelled = opts_col1.checkbox("Drop cancelled/refunded rows", value=True)
    agg_freq = opts_col2.selectbox("Aggregation", ("M", "W", "D"), index=0, format_func=lambda x: {"M":"Monthly","W":"Weekly","D":"Daily"}[x])
    top_n = st.slider("Top N categories to show", min_value=5, max_value=20, value=8)

    # preprocess
    schema = detect_schema(df)
    df = preprocess(df, schema=schema, drop_cancelled=drop_cancelled, fill_price_zero=True)

    # collect figures displayed in the UI so we can export exactly those
    figures_to_export = []

    # KPIs
    total_sales = float(df["Revenue"].sum())
    orders = df["OrderID"].nunique() if "OrderID" in df.columns else None
    aov = df.groupby("OrderID")["Revenue"].sum().mean() if "OrderID" in df.columns else None
    units = int(df["Quantity"].sum()) if "Quantity" in df.columns else None

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Sales", f"{total_sales:,.0f}")
    k2.metric("Avg Unique Orders", f"{orders:,}" if orders is not None else "N/A")
    k3.metric("Avg Order Value", f"{aov:,.2f}" if aov is not None else "N/A")
    k4.metric("Total Units", f"{units:,}" if units is not None else "N/A")

    st.markdown("---")
  ########################################## Plotting starts here ##########################################
    # Category bar
    st.subheader("Revenue by Category (top N)")
    cat = analyze_sales_by_category(df)
    if cat.empty:
        st.write("No Category data available.")
    else:
        cat_plot = cat.head(top_n).sort_values(ascending=True)
        # use a slightly wider figure for category bars to give more horizontal room
        fig = plt.figure(figsize=(8.0, 4.0), dpi=100)
        ax = fig.add_subplot(1, 1, 1)
        # use matplotlib barh to avoid seaborn palette/hue deprecation warning
        colors = sns.color_palette("viridis", len(cat_plot))
        ax.barh(cat_plot.index, cat_plot.values, color=colors)
        ax.set_xlabel("Revenue (EUR)")
        ax.xaxis.set_major_formatter(_currency_formatter)
        ax.set_ylabel("Category")
        # remove top/right spines
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        # increase tick padding
        ax.tick_params(axis="x", pad=6)
        _apply_human_formatter(ax, "x")
        # reduce number of x ticks to avoid crowding
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6, prune="both"))
        plt.tight_layout()
        # annotate
        total = cat.sum()
        for i, v in enumerate(cat_plot.values):
            pct = v / total * 100 if total else 0
            ax.text(v + max(cat_plot.values) * 0.01, i,
                    f"{_human_format(v)} ({pct:.0f}%)",
                    va="center", fontsize=9, color="#333333")
        st.pyplot(fig)
        figures_to_export.append((fig, "sales_by_category"))

    st.markdown("---")

    # Time series
    st.subheader("Revenue Trend")
    ts = sales_trends(df, freq=agg_freq)
    if ts.empty:
        st.write("No time series data available.")
    else:
        # ensure datetime and sort
        ts = ts.copy()
        ts["OrderDate"] = pd.to_datetime(ts["OrderDate"])
        ts = ts.sort_values("OrderDate")

        # wider figure so monthly detail is visible
        fig = plt.figure(figsize=(10.0, 4.0), dpi=100)
        ax = fig.add_subplot(1, 1, 1)

        # compute overall mean
        try:
            overall_mean = float(ts["Revenue"].mean())
        except Exception:
            overall_mean = None

        # plot line segments colored by whether they are above (green) or below (red) the overall mean
        x_dates = ts["OrderDate"].to_numpy()
        y_vals = ts["Revenue"].to_numpy()
        x_nums = mdates.date2num(x_dates)
        if len(x_nums) > 1:
            for i in range(len(x_nums) - 1):
                xm = [x_nums[i], x_nums[i + 1]]
                ym = [y_vals[i], y_vals[i + 1]]
                if overall_mean is None:
                    col = "tab:blue"
                else:
                    seg_mean = (y_vals[i] + y_vals[i + 1]) / 2.0
                    col = "green" if seg_mean >= overall_mean else "red"
                # convert numeric dates back to datetimes for plotting
                ax.plot(mdates.num2date(xm), ym, color=col, linewidth=1.5)
        else:
            ax.plot(x_dates, y_vals, color="tab:blue", linewidth=1.5)

        # plot markers on top for clarity
        ax.scatter(x_dates, y_vals, color="tab:blue", s=20, zorder=5)

        # overall average line (thin dashed) and label
        if overall_mean is not None:
            ax.axhline(overall_mean, color="gray", linestyle="--", linewidth=1)
            try:
                ax.annotate(
                    f" Avg: {_human_format(overall_mean)}",
                    (x_dates[0], overall_mean),
                    xytext=(0, 50),          # lift text 4 points
                    textcoords="offset points",
                    color="gray",
                    va="bottom",
                    ha="left",
                    fontsize=9
                    )
            except Exception:
                pass

        ax.set_xlabel("Order Date")
        ax.set_ylabel("Revenue")
        _apply_human_formatter(ax, "y")

        # major ticks = start of each year, label with year
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
        # minor ticks = place at monthly midpoints (15th) so labels don't coincide with year ticks
        try:
            start_dt = ts["OrderDate"].min()
            end_dt = ts["OrderDate"].max()
            # generate 1st of each month then shift to mid-month for label placement
            months_start = pd.date_range(start=start_dt.to_period('M').to_timestamp(), end=end_dt.to_period('M').to_timestamp(), freq='MS')
            months_mid = months_start + pd.Timedelta(days=14)
            ax.set_xticks(mdates.date2num(months_mid.to_pydatetime()), minor=True)
            # single-letter month label (uppercase) from the midpoint
            ax.xaxis.set_minor_formatter(FuncFormatter(lambda x, pos: mdates.num2date(x).strftime('%b')[0].upper()))
        except Exception:
            ax.xaxis.set_minor_locator(mdates.MonthLocator())
            ax.xaxis.set_minor_formatter(FuncFormatter(lambda x, pos: mdates.num2date(x).strftime('%b')[0]))

        # show major tick labels at bottom (years) and minor tick labels at top (months)
        ax.tick_params(which="major", axis="x", labelsize=10, rotation=0, labelbottom=True, labeltop=False)
        # place month numbers above the axis so they don't overlap with year labels
        # use a very small font and extra padding so '10','11','12' don't dominate
        ax.tick_params(which="minor", axis="x", labelsize=6, rotation=0, labelbottom=False, labeltop=True, pad=10)
        for lbl in ax.xaxis.get_minorticklabels():
            lbl.set_fontweight('light')
            lbl.set_visible(True)
            lbl.set_ha('center')
            lbl.set_color('black')
            try:
                # nudge labels slightly upward in axes coordinates
                y = lbl.get_position()[1]
                lbl.set_y(y + 0.02)
            except Exception:
                pass

        # make grid and layout tidy
        ax.grid(axis="x", which="minor", linestyle=":", linewidth=0.5)
        plt.tight_layout()
        st.pyplot(fig)
        figures_to_export.append((fig, "revenue_trend"))

    st.markdown("---")

    # Time series (Office Supplies vs Beverages)
    st.subheader("Revenue Trend: Office Supplies vs Beverages")

    def _get_cat_ts(cat_name):
        if "Category" not in df.columns:
            return None
        sub = df[df["Category"] == cat_name]
        if sub.empty:
            return None
        ts_cat = sales_trends(sub, freq=agg_freq)
        if ts_cat.empty:
            return None
        ts_cat = ts_cat.copy()
        ts_cat["OrderDate"] = pd.to_datetime(ts_cat["OrderDate"])
        ts_cat = ts_cat.sort_values("OrderDate")
        return ts_cat

    ts_os = _get_cat_ts("Office Supplies")
    ts_bev = _get_cat_ts("Beverages")

    if (ts_os is None or ts_os.empty) and (ts_bev is None or ts_bev.empty):
        st.write("No time series data available for Office Supplies or Beverages.")
    else:
        fig = plt.figure(figsize=(10.0, 4.0), dpi=100)
        ax = fig.add_subplot(1, 1, 1)

        if ts_os is not None and not ts_os.empty:
            ax.plot(ts_os["OrderDate"], ts_os["Revenue"], label="Office Supplies", color='tab:blue', linewidth=1.5)
            ax.scatter(ts_os["OrderDate"], ts_os["Revenue"], color='tab:blue', s=20, zorder=5)

        if ts_bev is not None and not ts_bev.empty:
            ax.plot(ts_bev["OrderDate"], ts_bev["Revenue"], label="Beverages", color='tab:green', linewidth=1.5)
            ax.scatter(ts_bev["OrderDate"], ts_bev["Revenue"], color='tab:green', s=20, zorder=5)

        ax.set_xlabel("Order Date")
        ax.set_ylabel("Revenue")
        _apply_human_formatter(ax, "y")
        ax.legend()

        # reusable xtick logic: base on available date ranges
        try:
            starts = []
            ends = []
            if ts_os is not None and not ts_os.empty:
                starts.append(ts_os["OrderDate"].min()); ends.append(ts_os["OrderDate"].max())
            if ts_bev is not None and not ts_bev.empty:
                starts.append(ts_bev["OrderDate"].min()); ends.append(ts_bev["OrderDate"].max())
            start_dt = min(starts)
            end_dt = max(ends)
            months_start = pd.date_range(start=start_dt.to_period('M').to_timestamp(), end=end_dt.to_period('M').to_timestamp(), freq='MS')
            months_mid = months_start + pd.Timedelta(days=14)
            ax.set_xticks(mdates.date2num(months_mid.to_pydatetime()), minor=True)
            ax.xaxis.set_minor_formatter(FuncFormatter(lambda x, pos: mdates.num2date(x).strftime('%b')[0].upper()))
        except Exception:
            ax.xaxis.set_minor_locator(mdates.MonthLocator())
            ax.xaxis.set_minor_formatter(FuncFormatter(lambda x, pos: mdates.num2date(x).strftime('%b')[0]))

        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
        ax.tick_params(which="major", axis="x", labelsize=10, rotation=0, labelbottom=True, labeltop=False)
        ax.tick_params(which="minor", axis="x", labelsize=6, rotation=0, labelbottom=False, labeltop=True, pad=10)
        for lbl in ax.xaxis.get_minorticklabels():
            lbl.set_fontweight('light')
            lbl.set_visible(True)
            lbl.set_ha('center')
            lbl.set_color('black')
            try:
                y = lbl.get_position()[1]
                lbl.set_y(y + 0.02)
            except Exception:
                pass

        ax.grid(axis="x", which="minor", linestyle=":", linewidth=0.5)
        plt.tight_layout()
        st.pyplot(fig)
        figures_to_export.append((fig, "revenue_trend_office_beverages"))

    st.markdown("---")


    # Scatter plot Revenue vs Price/Quantity with regression line
    st.subheader("Scatter: Revenue vs Price / Quantity")
    num_cols = df.select_dtypes(include=["number"]).columns.tolist()
    x_options = [c for c in ("Price", "Quantity") if c in num_cols]
    if "Revenue" not in num_cols or not x_options:
        st.write("Need numeric Revenue and Price/Quantity columns.")
    else:
        xcol = st.selectbox("X axis", options=x_options, index=0)
        fig = _fig_600x400()
        ax = fig.add_subplot(1, 1, 1)
        sns.scatterplot(data=df, x=xcol, y="Revenue", alpha=0.5, ax=ax)
        try:
            sns.regplot(data=df, x=xcol, y="Revenue", scatter=False, ax=ax, line_kws={"color": "red"})
        except Exception:
            pass
        ax.set_title(f"Revenue vs {xcol}")
        _apply_human_formatter(ax, "y")
        st.pyplot(fig)
        figures_to_export.append((fig, f"scatter_revenue_vs_{xcol.lower()}"))

    st.markdown("---")


    st.subheader("Revenue Distribution") # Histogram with mean/median lines which describe revenue distribution of all orders
    if "Revenue" not in num_cols:
        st.write("No numeric Revenue column available.")
    else:
        fig = _fig_600x400()
        ax = fig.add_subplot(1, 1, 1)
        sns.histplot(df["Revenue"], bins=30, kde=True, ax=ax)
        ax.set_xlabel("Revenue")
        ax.set_ylabel("Count")
        _apply_human_formatter(ax, "x")
        st.pyplot(fig)
        figures_to_export.append((fig, "revenue_distribution"))
        try:
            mean_rev = df["Revenue"].mean()
            median_rev = df["Revenue"].median()
            ax.axvline(mean_rev, color="red", linestyle="--", label="Mean")
            ax.axvline(median_rev, color="green", linestyle="--", label="Median")
            ax.legend()
        except Exception:
            pass
        try:
            st.write(f"Mean Revenue: {mean_rev:,.2f}, Median Revenue: {median_rev:,.2f}")
        except Exception:
            pass


        st.markdown("---")

        st.subheader("Country of Sale Distribution") # Bar plot of sales by country
        if "Country" not in df.columns:
            st.write("No Country column available.")
        else:
                country_sales = df.groupby("Country")["Revenue"].sum().sort_values(ascending=False)
                # dynamic figure height so many countries don't overlap
                n = len(country_sales)
                height = max(4, n * 0.22)  # 0.22 inch per country gives readable spacing
                fig = plt.figure(figsize=(6.0, height), dpi=100)
                ax = fig.add_subplot(1, 1, 1)
                # spacing between bars using explicit y positions
                colors = sns.color_palette("viridis", n)
                y = list(range(n))
                ax.barh(y, country_sales.values, height=0.6, color=colors)
                ax.set_yticks(y)
                ax.set_yticklabels(country_sales.index, fontsize=9)
                ax.set_xlabel("Revenue")
                ax.set_ylabel("Country")
                # annotate values (before rendering) — use small font to avoid overlap
                try:
                    total = country_sales.sum()
                    maxv = max(country_sales.values) if n else 0
                    for i, v in enumerate(country_sales.values):
                        pct = v / total * 100 if total else 0
                        ax.text(v + maxv * 0.005, i, f"{_human_format(v)} ({pct:.0f}%)", va="center", fontsize=8)
                except Exception:
                    pass
                _apply_human_formatter(ax, "x")
                plt.tight_layout()
                st.pyplot(fig)
                figures_to_export.append((fig, "sales_by_country"))
                st.write("Revenue axis formatted in K/M/B for readability (e.g. 10M = 10 million).")
        st.markdown("---")


        st.subheader("Seasonal Sales Patterns")
        if "OrderDate" not in df.columns:
            st.write("No OrderDate column available.")
        else:
            # ensure months 1-12 are present (fill missing with 0)
            df["Month"] = df["OrderDate"].dt.month
            month_sales = df.groupby("Month")["Revenue"].sum().reindex(range(1, 13), fill_value=0)

            # sort ascending so highest revenue appears at top in horizontal bar chart
            month_sales_sorted = month_sales.sort_values(ascending=True)

            # wider figure so x-axis (revenue) is easy to read
            fig = plt.figure(figsize=(9.0, 4.0), dpi=100)
            ax = fig.add_subplot(1, 1, 1)

            # color months above-or-equal to mean as green, others red
            try:
                mean_ms = month_sales.mean()
            except Exception:
                mean_ms = 0
            colors = ["green" if v >= mean_ms and v > 0 else "red" if v < mean_ms else "#cccccc" for v in month_sales_sorted.values]

            # use abbreviated month names for y labels
            month_labels = [calendar.month_abbr[m] for m in month_sales_sorted.index]
            ax.barh(month_labels, month_sales_sorted.values, color=colors, height=0.6)
            ax.set_xlabel("Revenue")
            ax.set_ylabel("Month")
            ax.set_title("Revenue by Month (green = >= average, red = below average)")
            _apply_human_formatter(ax, "x")

            # annotate values on bars
            try:
                maxv = max(month_sales_sorted.values) if len(month_sales_sorted) else 0
                for i, v in enumerate(month_sales_sorted.values):
                    ax.text(v + (maxv * 0.01 if maxv else 0.0), i, _human_format(v), va="center", fontsize=9)
            except Exception:
                pass

            plt.tight_layout()
            st.pyplot(fig)
            figures_to_export.append((fig, "seasonal_sales_patterns"))
            st.write("Shows revenue per month; green months are at-or-above the monthly average, red months are below average.")
        st.markdown("---")

  
            
 ########################################### Plotting ends here ##########################################

    # Top catergories table
    st.subheader("Top Categories by Revenue")
    try:
        top_df = top_products(df, n=5)
        st.dataframe(top_df)
    except Exception as e:
        st.write("Could not compute top categories:", e)
        

    st.markdown("---")
 
    # Export figures (creates timestamped folder)
    if st.button("Export figures to timestamped folder"):
        out = visualize_all(df, figures=figures_to_export)
        st.success(f"Figures and manifest written to {out}")

    st.info("Use the 'Export figures' button to save PNGs + manifest for reproducibility.")

if __name__ == "__main__":
    # When started with `streamlit run` Streamlit provides a ScriptRunContext.
    # Avoid executing run_streamlit() when user runs `python app.py` directly.
    try:
        has_ctx = False
        if st is not None:
            # guard: API may vary; safe call wrapped in try
            try:
                from streamlit.runtime.scriptrunner import get_script_run_ctx
                has_ctx = get_script_run_ctx() is not None
            except Exception:
                has_ctx = False
        if not has_ctx:
            print("Start the dashboard with: streamlit run app.py")
        else:
            run_streamlit()
    except Exception as e:
        print("Could not determine Streamlit context. Start with: streamlit run app.py. Error:", e)
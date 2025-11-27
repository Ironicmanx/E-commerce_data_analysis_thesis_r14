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


def _fig_600x400():
    # Matplotlib figsize in inches at 100 dpi -> 600x400 px
    fig = plt.figure(figsize=(6.0, 4.0), dpi=100)
    return fig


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
        sample_path = st.text_input("Or provide path to CSV:", value="data/Amazon Sale Report.csv")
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

    # KPIs
    total_sales = float(df["Revenue"].sum())
    orders = df["OrderID"].nunique() if "OrderID" in df.columns else None
    aov = df.groupby("OrderID")["Revenue"].sum().mean() if "OrderID" in df.columns else None
    units = int(df["Quantity"].sum()) if "Quantity" in df.columns else None

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Sales", f"₹{total_sales:,.0f}")
    k2.metric("Unique Orders", f"{orders:,}" if orders is not None else "N/A")
    k3.metric("Avg Order Value", f"₹{aov:,.2f}" if aov is not None else "N/A")
    k4.metric("Total Units", f"{units:,}" if units is not None else "N/A")

    st.markdown("---")

    # Category bar
    st.subheader("Revenue by Category (top N)")
    cat = analyze_sales_by_category(df)
    if cat.empty:
        st.write("No Category data available.")
    else:
        cat_plot = cat.head(top_n).sort_values(ascending=True)
        fig = _fig_600x400()
        ax = fig.add_subplot(1, 1, 1)
        # use matplotlib barh to avoid seaborn palette/hue deprecation warning
        colors = sns.color_palette("viridis", len(cat_plot))
        ax.barh(cat_plot.index, cat_plot.values, color=colors)
        ax.set_xlabel("Revenue")
        ax.set_ylabel("Category")
        # annotate
        total = cat.sum()
        for i, v in enumerate(cat_plot.values):
            pct = v / total * 100 if total else 0
            ax.text(v + max(cat_plot.values) * 0.005, i, f"₹{v:,.0f} ({pct:.0f}%)", va="center")
        st.pyplot(fig)

    st.markdown("---")

    # Time series
    st.subheader("Revenue Trend")
    ts = sales_trends(df, freq=agg_freq)
    if ts.empty:
        st.write("No time series data available.")
    else:
        fig = _fig_600x400()
        ax = fig.add_subplot(1, 1, 1)
        sns.lineplot(data=ts, x="OrderDate", y="Revenue", marker="o", ax=ax)
        ax.set_xlabel("Order Date")
        ax.set_ylabel("Revenue")
        st.pyplot(fig)

    st.markdown("---")

    # Top products
    st.subheader("Top Products by Revenue")
    try:
        top_df = top_products(df, n=10)
        st.dataframe(top_df)
    except Exception as e:
        st.write("Could not compute top products:", e)

    st.markdown("---")

    # --- ADDED: relationship plots (no heatmaps) ---
    st.subheader("Relationship plots (no heatmaps)")

    num_cols = df.select_dtypes(include=["number"]).columns.tolist()
    cat_cols = [c for c in df.columns if df[c].dtype == "object" or str(df[c].dtype).startswith("category")]

    if not num_cols:
        st.write("No numeric columns available for relationship plots.")
    else:
        plot_choice = st.selectbox(
            "Choose plot type",
            options=[
                "Scatter + regression",
                "Hexbin density",
                "Boxplot / Violin by Category",
                "Rolling average revenue",
                "Pareto: top products cumulative",
            ],
        )

        try:
            if plot_choice == "Scatter + regression":
                x_def = "Price" if "Price" in num_cols else num_cols[0]
                y_def = "Revenue" if "Revenue" in num_cols else num_cols[0]
                xcol = st.selectbox("X axis", options=num_cols, index=num_cols.index(x_def) if x_def in num_cols else 0)
                ycol = st.selectbox("Y axis", options=num_cols, index=num_cols.index(y_def) if y_def in num_cols else 0)
                fig = _fig_600x400()
                ax = fig.add_subplot(1, 1, 1)
                sns.scatterplot(data=df, x=xcol, y=ycol, alpha=0.5, ax=ax)
                try:
                    sns.regplot(data=df, x=xcol, y=ycol, scatter=False, ax=ax, line_kws={"color": "red"})
                except Exception:
                    pass
                ax.set_title(f"{ycol} vs {xcol}")
                st.pyplot(fig)

            elif plot_choice == "Hexbin density":
                if "Revenue" not in num_cols and len(num_cols) < 2:
                    st.write("Need at least two numeric columns for hexbin.")
                else:
                    x_def = "Price" if "Price" in num_cols else num_cols[0]
                    y_def = "Revenue" if "Revenue" in num_cols else (num_cols[1] if len(num_cols) > 1 else num_cols[0])
                    xcol = st.selectbox("X axis", options=num_cols, index=num_cols.index(x_def) if x_def in num_cols else 0)
                    ycol = st.selectbox("Y axis", options=num_cols, index=num_cols.index(y_def) if y_def in num_cols else 0)
                    gridsize = st.slider("Gridsize", min_value=20, max_value=200, value=60)
                    fig = _fig_600x400()
                    ax = fig.add_subplot(1, 1, 1)
                    ax.hexbin(df[xcol].dropna(), df[ycol].dropna(), gridsize=gridsize, cmap="Blues", mincnt=1)
                    ax.set_xlabel(xcol)
                    ax.set_ylabel(ycol)
                    ax.set_title(f"Hexbin: {ycol} vs {xcol}")
                    st.pyplot(fig)

            elif plot_choice == "Boxplot / Violin by Category":
                if not cat_cols or not num_cols:
                    st.write("Need at least one categorical and one numeric column.")
                else:
                    catcol = st.selectbox("Category column", options=cat_cols)
                    numcol = st.selectbox("Numeric column", options=num_cols)
                    kind = st.radio("Kind", options=["Boxplot", "Violin"])
                    fig = _fig_600x400()
                    ax = fig.add_subplot(1, 1, 1)
                    try:
                        if kind == "Boxplot":
                            sns.boxplot(data=df, x=catcol, y=numcol, ax=ax)
                        else:
                            sns.violinplot(data=df, x=catcol, y=numcol, ax=ax)
                        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right")
                        ax.set_title(f"{kind} of {numcol} by {catcol}")
                        st.pyplot(fig)
                    except Exception as e:
                        st.write("Could not render plot:", e)

            elif plot_choice == "Rolling average revenue":
                if "OrderDate" in df.columns and "Revenue" in df.columns:
                    window = st.slider("Rolling window (periods)", min_value=2, max_value=52, value=4)
                    ts_local = sales_trends(df, freq=agg_freq) if "ts" not in locals() else ts
                    if ts_local.empty:
                        st.write("No time series data available.")
                    else:
                        fig = _fig_600x400()
                        ax = fig.add_subplot(1, 1, 1)
                        ts_local = ts_local.sort_values("OrderDate")
                        ax.plot(ts_local["OrderDate"], ts_local["Revenue"], label="Revenue", marker="o")
                        ax.plot(ts_local["OrderDate"], ts_local["Revenue"].rolling(window=window, min_periods=1).mean(), label=f"{window}-period rolling avg", color="red")
                        ax.set_xlabel("Order Date")
                        ax.set_ylabel("Revenue")
                        ax.legend()
                        st.pyplot(fig)
                else:
                    st.write("OrderDate and Revenue required for rolling average.")

            elif plot_choice == "Pareto: top products cumulative":
                try:
                    topn = st.slider("Top N products", min_value=5, max_value=50, value=10)
                    prod = top_products(df, n=topn * 5)  # get more then trim
                    if prod is None or prod.empty:
                        st.write("No product revenue data.")
                    else:
                        prod = prod.groupby("Product")["Revenue"].sum().sort_values(ascending=False)
                        prod = prod.head(topn)
                        cum = prod.cumsum()
                        pct = cum / prod.sum() * 100
                        fig = _fig_600x400()
                        ax = fig.add_subplot(1, 1, 1)
                        ax.bar(prod.index, prod.values, label="Revenue")
                        ax2 = ax.twinx()
                        ax2.plot(prod.index, pct.values, color="red", marker="o", label="Cumulative %")
                        ax.set_xticklabels(prod.index, rotation=45, ha="right")
                        ax.set_ylabel("Revenue")
                        ax2.set_ylabel("Cumulative %")
                        ax.set_title("Pareto: Top products")
                        st.pyplot(fig)
                except Exception as e:
                    st.write("Could not compute Pareto:", e)
        except Exception as e:
            st.write("Plot failed:", e)

    st.markdown("---")

    # Export figures (creates timestamped folder)
    if st.button("Export figures to timestamped folder"):
        out = visualize_all(df)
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
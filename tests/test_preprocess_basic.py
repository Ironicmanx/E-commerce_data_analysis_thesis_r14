import os
import sys
# ensure project root is importable for tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
from ecommerce_analysis import detect_schema, preprocess

def test_detect_schema_basic():
    df = pd.DataFrame({
        "Date": ["2022-04-30"],
        "Amount": ["1,000"],
        "Qty": [1],
        "Order ID": ["o1"],
        "Category": ["set"],
        "Status": ["Shipped"]
    })
    schema = detect_schema(df)
    assert schema["date"] is not None
    assert schema["price"] is not None
    assert schema["qty"] is not None
    assert schema["order_id"] is not None
    assert schema["category"] is not None
    assert schema["status"] is not None

def test_preprocess_computes_revenue_and_qty_defaults():
    df = pd.DataFrame({
        "Date": ["2022-04-30", "2022-05-01"],
        "Amount": ["1,000", "2,000"],
        "Qty": [1, 2],
        "Order ID": ["o1", "o2"],
        "Category": ["top", "top"],
        "Status": ["Shipped", "Shipped"]
    })
    schema = detect_schema(df)
    out = preprocess(df, schema=schema, drop_cancelled=False, fill_price_zero=True, qty_default=1)
    assert "Revenue" in out.columns
    # 1000 + (2000*2) == 5000
    assert int(out["Revenue"].sum()) == 5000

def test_preprocess_drops_cancelled_by_default():
    df = pd.DataFrame({
        "Date": ["2022-04-30", "2022-04-30"],
        "Amount": ["100", "200"],
        "Qty": [1, 1],
        "Order ID": ["o1", "o2"],
        "Category": ["a", "b"],
        "Status": ["Cancelled", "Shipped"]
    })
    schema = detect_schema(df)
    out = preprocess(df, schema=schema, drop_cancelled=True, fill_price_zero=True)
    # only one row should remain (the Shipped one)
    assert len(out) == 1
    assert out.iloc[0]["Status"].lower() != "cancelled"
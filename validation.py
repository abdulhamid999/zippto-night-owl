"""Reproduce the robustness checks with python validation.py [archive.zip]."""
import sys

import numpy as np
import pandas as pd

from model import load


def validate_trial(x, a):
    arms = {"control": 25, "free_delivery": 0}
    if a.customer_id.isna().any() or not a.customer_id.is_unique:
        raise ValueError("Missing or repeated assignment ID")
    if set(a.experiment_group) != set(arms) or not a.assigned_at.eq("2026-09-28").all():
        raise ValueError("Unexpected arm or assignment date")
    observed = x.customer_id.map(a.set_index("customer_id").experiment_group)
    if observed.isna().any() or not observed.equals(x.arm):
        raise ValueError("Assignment and orders disagree")
    night = x[x.hour < 4]
    if not night.delivery_fee.eq(night.arm.map(arms)).all():
        raise ValueError("Night fee differs from assignment")
    totals = night.assign(variable=night.cm + night.fixed).groupby("customer_id").agg(
        orders=("order_id", "size"), variable=("variable", "sum"))
    return a.set_index("customer_id")[["experiment_group"]].join(totals).fillna(0)


def bootstrap(users, draws=2000, seed=2026):
    """Resample whole customers within arms, retaining all zero-order users."""
    rng = np.random.default_rng(seed)
    samples = []
    for arm in ("control", "free_delivery"):
        values = users.loc[users.experiment_group == arm, ["orders", "variable"]].to_numpy()
        if not len(values) or not values[:, 0].sum():
            raise ValueError("Each arm needs night orders")
        means = np.empty((draws, 2))
        for i in range(draws):
            means[i] = values[rng.integers(len(values), size=len(values))].mean(axis=0)
        samples.append(means)
    control, free = samples
    if (control[:, 0] == 0).any():
        raise ValueError("Relative lift undefined for a zero control resample")
    lift = 100 * (free[:, 0] / control[:, 0] - 1)
    margin = free[:, 1] - control[:, 1]
    return np.percentile(lift, [2.5, 97.5]), np.percentile(margin, [2.5, 97.5])


def backtest(y):
    """Fixed-origin forecasts use only observations known at each cutoff."""
    if list(y.index) != list(range(1, 9)) or y.isna().any():
        raise ValueError("Expected eight consecutive launch weeks")
    rows = []
    for cutoff in range(4, 8):
        past = y.iloc[:cutoff]
        for horizon in range(1, 9-cutoff):
            actual = y.loc[cutoff+horizon]
            rows.append((cutoff, horizon, actual, past.iloc[-1],
                         past.tail(2).mean(), past.tail(4).mean()))
    return pd.DataFrame(rows, columns=["cutoff", "horizon", "actual", "last", "mean2", "mean4"])


def diagnostics(x, a):
    users = validate_trial(x, a)
    lift, margin = bootstrap(users)
    weekly = x[x.hour < 4].groupby("week").size()
    folds = backtest(weekly)
    errors = folds[["last", "mean2", "mean4"]].sub(folds.actual, axis=0).abs()
    table = errors.groupby(folds.horizon).mean()
    table.insert(0, "origins", folds.groupby("horizon").size())
    return f"""
## Experiment and forecast checks

All {len(users):,} assignments were unique and dated 28 September. All observed night fees matched assignment (INR 25 control and zero treated). The analysis retains {(users.orders == 0).sum():,} users without night deliveries.

Resampling customers within each arm 2,000 times (seed 2026) gives 95% percentile intervals of {lift[0]:.2f}% to {lift[1]:.2f}% for frequency lift and INR {margin[0]:.2f} to {margin[1]:.2f} for the change in variable contribution per assignee. Repeated orders stay together. Shared capacity could still link different customers.

Mean absolute errors in orders by weeks ahead. Each forecast freezes the last observation or the trailing two- or four-week mean at its origin, starting after week four.

{table.to_markdown(floatfmt=".2f")}

The original four-week average remains a planning baseline. Only one origin supports a full four-week test. Reassess after any fee change.
"""


if __name__ == "__main__":
    orders, assignments, _ = load(sys.argv[1] if len(sys.argv) > 1 else None)
    print(diagnostics(orders, assignments))

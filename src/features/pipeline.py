"""Reusable pre-dispatch feature engineering pipeline with causal Bayesian encodings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from src.data.build_dataset import haversine_km
from src.data.validator import assert_no_leakage, load_config

DEFAULT_FORBIDDEN_COLUMNS: tuple[str, ...] = (
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "review_score",
    "review_comment_message",
)

RAW_NUMERIC_DEFAULTS: dict[str, float] = {
    "distance_km": 0.0,
    "is_interstate": 0.0,
    "promised_sla_days": 10.0,
    "item_count": 1.0,
    "total_price": 100.0,
    "total_freight": 20.0,
    "total_weight_g": 500.0,
    "total_volume_cm3": 1000.0,
}

FEATURE_COLUMNS: list[str] = [
    "distance_km",
    "is_interstate",
    "promised_sla_days",
    "item_count",
    "total_price",
    "total_freight",
    "freight_to_price_ratio",
    "total_weight_g",
    "total_volume_cm3",
    "km_per_sla_day",
    "weight_per_item_g",
    "volumetric_weight_g",
    "chargeable_weight_g",
    "purchase_hour",
    "purchase_dayofweek",
    "is_weekend",
    "purchase_month",
    "is_q4_peak",
    "seller_hist_late_rate",
    "seller_order_count",
    "route_hist_late_rate",
    "route_order_count",
    "category_hist_late_rate",
]


class OrderRiskFeaturePipeline(BaseEstimator, TransformerMixin):
    """Scikit-learn transformer ensuring training-serving parity and zero leakage."""

    FEATURE_COLUMNS: list[str] = FEATURE_COLUMNS

    def __init__(
        self,
        smoothing_m: float = 10.0,
        volumetric_divisor: float = 5000.0,
        forbidden_columns: list[str] | None = None,
    ) -> None:
        self.smoothing_m = float(smoothing_m)
        self.volumetric_divisor = float(volumetric_divisor)
        self.forbidden_columns = forbidden_columns

    def _resolved_forbidden_columns(self) -> list[str]:
        if self.forbidden_columns is not None:
            return list(self.forbidden_columns)
        cfg_path = Path("configs/config.yaml")
        if cfg_path.is_file():
            cfg = load_config(str(cfg_path))
            return list(cfg.get("data", {}).get("forbidden_leakage_columns", []))
        return list(DEFAULT_FORBIDDEN_COLUMNS)

    @staticmethod
    def _num_series(df: pd.DataFrame, col: str, default: float) -> pd.Series:
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce")
        return pd.Series(np.nan, index=df.index, dtype=float)

    @staticmethod
    def _str_series(df: pd.DataFrame, col: str, default: str = "UNK") -> pd.Series:
        if col in df.columns:
            return df[col].fillna(default).astype(str)
        return pd.Series(default, index=df.index, dtype=str)

    def _compute_base_features(
        self,
        df: pd.DataFrame,
        impute_medians: dict[str, float] | None = None,
    ) -> pd.DataFrame:
        """Compute deterministic pre-dispatch logistics and temporal features."""
        work = pd.DataFrame(index=df.index)

        purchase_ts = pd.to_datetime(
            df.get("order_purchase_timestamp"), errors="coerce"
        ).fillna(pd.Timestamp("2018-01-01 12:00:00"))
        est_ts = pd.to_datetime(
            df.get("order_estimated_delivery_date"), errors="coerce"
        ).fillna(purchase_ts + pd.Timedelta(days=10))

        seller_state = self._str_series(df, "seller_state", "UNK")
        customer_state = self._str_series(df, "customer_state", "UNK")

        # Support both Step 1 parquet names (customer_lat/lng) and API names (cust_lat/lng).
        cust_lat_col = "cust_lat" if "cust_lat" in df.columns else "customer_lat"
        cust_lng_col = "cust_lng" if "cust_lng" in df.columns else "customer_lng"
        has_coords = all(
            c in df.columns
            for c in ("seller_lat", "seller_lng", cust_lat_col, cust_lng_col)
        )

        if "distance_km" in df.columns:
            distance_km = pd.to_numeric(df["distance_km"], errors="coerce")
            if has_coords and distance_km.isna().any():
                computed_dist = pd.Series(
                    haversine_km(
                        df["seller_lat"],
                        df["seller_lng"],
                        df[cust_lat_col],
                        df[cust_lng_col],
                    ),
                    index=df.index,
                )
                distance_km = distance_km.fillna(computed_dist)
        elif has_coords:
            distance_km = pd.Series(
                haversine_km(
                    df["seller_lat"],
                    df["seller_lng"],
                    df[cust_lat_col],
                    df[cust_lng_col],
                ),
                index=df.index,
            )
        else:
            distance_km = pd.Series(np.nan, index=df.index, dtype=float)

        if "is_interstate" in df.columns:
            is_interstate = pd.to_numeric(df["is_interstate"], errors="coerce")
        else:
            is_interstate = (seller_state != customer_state).astype(float)

        if "promised_sla_days" in df.columns:
            promised_sla_days = pd.to_numeric(df["promised_sla_days"], errors="coerce")
        else:
            promised_sla_days = (est_ts - purchase_ts).dt.total_seconds() / 86400.0

        work["distance_km"] = distance_km
        work["is_interstate"] = is_interstate
        work["promised_sla_days"] = promised_sla_days
        work["item_count"] = self._num_series(df, "item_count", 1.0)
        work["total_price"] = self._num_series(df, "total_price", 100.0)
        work["total_freight"] = self._num_series(df, "total_freight", 20.0)
        work["total_weight_g"] = self._num_series(df, "total_weight_g", 500.0)
        work["total_volume_cm3"] = self._num_series(df, "total_volume_cm3", 1000.0)

        # Impute base numeric inputs before derived ratios so missing values never propagate NaNs.
        if impute_medians is not None:
            for col, default_val in RAW_NUMERIC_DEFAULTS.items():
                fill_val = impute_medians.get(col, default_val)
                work[col] = work[col].fillna(fill_val)

        if "freight_to_price_ratio" in df.columns:
            ftp = pd.to_numeric(df["freight_to_price_ratio"], errors="coerce")
        else:
            ftp = pd.Series(np.nan, index=df.index, dtype=float)
        computed_ftp = work["total_freight"] / (
            np.maximum(work["total_price"], 0.0) + 1e-5
        )
        work["freight_to_price_ratio"] = ftp.fillna(computed_ftp)

        work["km_per_sla_day"] = work["distance_km"] / np.maximum(
            work["promised_sla_days"], 1.0
        )
        work["weight_per_item_g"] = work["total_weight_g"] / np.maximum(
            work["item_count"], 1.0
        )
        work["volumetric_weight_g"] = (
            work["total_volume_cm3"] / self.volumetric_divisor
        ) * 1000.0
        work["chargeable_weight_g"] = np.maximum(
            work["total_weight_g"], work["volumetric_weight_g"]
        )

        work["purchase_hour"] = purchase_ts.dt.hour.astype(float)
        work["purchase_dayofweek"] = purchase_ts.dt.day_of_week.astype(float)
        work["is_weekend"] = (work["purchase_dayofweek"] >= 5).astype(float)
        work["purchase_month"] = purchase_ts.dt.month.astype(float)
        work["is_q4_peak"] = work["purchase_month"].isin([11.0, 12.0]).astype(float)

        work["_purchase_ts"] = purchase_ts
        work["_seller_id"] = self._str_series(df, "seller_id", "UNK")
        work["_route_corridor"] = seller_state + "_" + customer_state
        work["_primary_category"] = self._str_series(df, "primary_category", "UNK")
        return work

    @staticmethod
    def _build_group_lookup(
        keys: pd.Series,
        targets: pd.Series,
        global_rate: float,
        smoothing_m: float,
    ) -> dict[str, tuple[float, int]]:
        agg = (
            pd.DataFrame({"key": keys.values, "y": targets.values})
            .groupby("key", sort=False)
            .agg(sum_late=("y", "sum"), count=("y", "count"))
        )
        agg["smoothed_rate"] = (agg["sum_late"] + smoothing_m * global_rate) / (
            agg["count"] + smoothing_m
        )
        return {
            str(key): (float(rate), int(cnt))
            for key, rate, cnt in zip(
                agg.index, agg["smoothed_rate"], agg["count"], strict=False
            )
        }

    @staticmethod
    def _causal_expanding_stats(
        keys: pd.Series,
        targets: pd.Series,
        timestamps: pd.Series,
        global_rate: float,
        smoothing_m: float,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Compute strictly prior Bayesian-smoothed rates and counts in chronological order."""
        order_idx = timestamps.argsort(kind="mergesort").to_numpy()
        inv_idx = np.argsort(order_idx)

        ordered = pd.DataFrame(
            {
                "key": keys.iloc[order_idx].to_numpy(),
                "y": targets.iloc[order_idx].to_numpy(dtype=float),
            }
        )
        grouped = ordered.groupby("key", sort=False)["y"]
        prior_count = grouped.cumcount().to_numpy(dtype=float)
        prior_late = (grouped.cumsum() - ordered["y"]).to_numpy(dtype=float)
        prior_rate = (prior_late + smoothing_m * global_rate) / (
            prior_count + smoothing_m
        )
        return prior_rate[inv_idx], prior_count[inv_idx]

    def fit(
        self, X: pd.DataFrame, y: pd.Series | np.ndarray
    ) -> OrderRiskFeaturePipeline:
        """Fit training medians and end-of-train Bayesian lookup dictionaries."""
        assert_no_leakage(X.columns, self._resolved_forbidden_columns())
        y_series = pd.Series(np.asarray(y, dtype=float), index=X.index)

        base = self._compute_base_features(X, impute_medians=None)
        self.global_late_rate_: float = (
            float(y_series.mean()) if len(y_series) else 0.08
        )

        self.numeric_medians_: dict[str, float] = {}
        for col, default_val in RAW_NUMERIC_DEFAULTS.items():
            med = base[col].median()
            self.numeric_medians_[col] = float(med) if pd.notna(med) else default_val

        self.seller_stats_: dict[str, tuple[float, int]] = self._build_group_lookup(
            base["_seller_id"], y_series, self.global_late_rate_, self.smoothing_m
        )
        self.route_stats_: dict[str, tuple[float, int]] = self._build_group_lookup(
            base["_route_corridor"], y_series, self.global_late_rate_, self.smoothing_m
        )
        self.category_stats_: dict[str, tuple[float, int]] = self._build_group_lookup(
            base["_primary_category"],
            y_series,
            self.global_late_rate_,
            self.smoothing_m,
        )
        return self

    def fit_transform(
        self,
        X: pd.DataFrame,
        y: pd.Series | np.ndarray | None = None,
        **fit_params: Any,
    ) -> pd.DataFrame:
        """Fit full training lookups, then encode training rows strictly point-in-time."""
        if y is None:
            raise ValueError("Target y is required for fit_transform().")
        assert_no_leakage(X.columns, self._resolved_forbidden_columns())

        self.fit(X, y)
        y_series = pd.Series(np.asarray(y, dtype=float), index=X.index)
        work = self._compute_base_features(X, impute_medians=self.numeric_medians_)

        s_rate, s_cnt = self._causal_expanding_stats(
            work["_seller_id"],
            y_series,
            work["_purchase_ts"],
            self.global_late_rate_,
            self.smoothing_m,
        )
        r_rate, r_cnt = self._causal_expanding_stats(
            work["_route_corridor"],
            y_series,
            work["_purchase_ts"],
            self.global_late_rate_,
            self.smoothing_m,
        )
        c_rate, _ = self._causal_expanding_stats(
            work["_primary_category"],
            y_series,
            work["_purchase_ts"],
            self.global_late_rate_,
            self.smoothing_m,
        )

        work["seller_hist_late_rate"] = s_rate
        work["seller_order_count"] = s_cnt
        work["route_hist_late_rate"] = r_rate
        work["route_order_count"] = r_cnt
        work["category_hist_late_rate"] = c_rate
        return self._finalize_frame(work)

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Transform validation, test, or live orders using fitted lookup tables."""
        assert_no_leakage(X.columns, self._resolved_forbidden_columns())
        work = self._compute_base_features(X, impute_medians=self.numeric_medians_)

        default_pair = (self.global_late_rate_, 0)
        seller_mapped = work["_seller_id"].map(
            lambda k: self.seller_stats_.get(k, default_pair)
        )
        route_mapped = work["_route_corridor"].map(
            lambda k: self.route_stats_.get(k, default_pair)
        )
        cat_mapped = work["_primary_category"].map(
            lambda k: self.category_stats_.get(k, default_pair)
        )

        work["seller_hist_late_rate"] = [pair[0] for pair in seller_mapped]
        work["seller_order_count"] = [float(pair[1]) for pair in seller_mapped]
        work["route_hist_late_rate"] = [pair[0] for pair in route_mapped]
        work["route_order_count"] = [float(pair[1]) for pair in route_mapped]
        work["category_hist_late_rate"] = [pair[0] for pair in cat_mapped]
        return self._finalize_frame(work)

    def _finalize_frame(self, work: pd.DataFrame) -> pd.DataFrame:
        out = work[self.FEATURE_COLUMNS].astype(float)
        if out.isna().any().any():
            out = out.fillna(0.0)
        return out

    def get_feature_names_out(self, input_features: Any = None) -> np.ndarray:
        """Return ordered feature column names for sklearn, LightGBM, and SHAP."""
        return np.asarray(self.FEATURE_COLUMNS, dtype=object)


def main() -> None:
    """Smoke test OrderRiskFeaturePipeline on the chronological 70/15/15 split."""
    cfg = load_config("configs/config.yaml")
    df = pd.read_parquet(cfg["paths"]["processed_dataset"])

    n_rows = len(df)
    train_end = int(n_rows * float(cfg["split"]["train_ratio"]))
    val_end = int(
        n_rows * (float(cfg["split"]["train_ratio"]) + float(cfg["split"]["val_ratio"]))
    )

    train_df = df.iloc[:train_end]
    val_df = df.iloc[train_end:val_end]
    test_df = df.iloc[val_end:]

    feat_cfg = cfg["features"]
    pipeline = OrderRiskFeaturePipeline(
        smoothing_m=float(feat_cfg["bayesian_smoothing_m"]),
        volumetric_divisor=float(feat_cfg["volumetric_divisor"]),
        forbidden_columns=list(cfg["data"]["forbidden_leakage_columns"]),
    )

    X_train = pipeline.fit_transform(
        train_df.drop(columns=["is_late"]), train_df["is_late"]
    )
    X_val = pipeline.transform(val_df.drop(columns=["is_late"]))
    X_test = pipeline.transform(test_df.drop(columns=["is_late"]))

    for split_name, frame in [
        ("Train", X_train),
        ("Validation", X_val),
        ("Test", X_test),
    ]:
        assert not frame.isna().any().any(), f"NaNs found in {split_name}"
        assert list(frame.columns) == list(pipeline.get_feature_names_out())

    print("=== OrderRiskFeaturePipeline Smoke Test ===")
    print(
        f"Engineered features ({len(pipeline.FEATURE_COLUMNS)}): {pipeline.FEATURE_COLUMNS}"
    )
    print(f"Shapes -> Train={X_train.shape}, Val={X_val.shape}, Test={X_test.shape}")
    print(f"Global train late rate: {pipeline.global_late_rate_:.4f}")
    print("\nTrain feature summary (mean / std):")
    print(X_train.agg(["mean", "std"]).T.round(3))


if __name__ == "__main__":
    main()

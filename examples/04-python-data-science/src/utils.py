"""Utility functions for data science workflows."""
import hashlib
import json
import logging
import os
import pickle
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Union

import numpy as np

logger = logging.getLogger(__name__)


def set_seed(seed: int = 42) -> None:
    """Set random seeds for reproducibility."""
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    logger.debug(f"Random seed set to {seed}")


def get_device(device: str = "auto") -> str:
    """Determine compute device."""
    if device == "auto":
        try:
            import torch
            if torch.cuda.is_available():
                return "cuda"
            elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                return "mps"
        except ImportError:
            pass
    return device if device in ("cpu", "cuda", "mps") else "cpu"


def timer(name: str = "Operation") -> Generator[None, None, None]:
    """Context manager for timing operations."""
    start = time.perf_counter()
    logger.info(f"{name} started")
    try:
        yield
    finally:
        elapsed = time.perf_counter() - start
        logger.info(f"{name} completed in {elapsed:.3f}s")


@contextmanager
def log_time(operation: str) -> Generator[None, None, None]:
    """Context manager for logging execution time."""
    start = time.time()
    logger.info(f"Starting: {operation}")
    try:
        yield
    finally:
        elapsed = time.time() - start
        logger.info(f"Completed: {operation} in {elapsed:.3f}s")


def hash_array(arr: np.ndarray) -> str:
    """Compute hash of numpy array for caching."""
    return hashlib.sha256(arr.tobytes()).hexdigest()[:16]


def save_json(data: Dict[str, Any], path: Path, indent: int = 2) -> None:
    """Save dictionary as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=indent, default=str)
    logger.debug(f"Saved JSON to {path}")


def load_json(path: Path) -> Dict[str, Any]:
    """Load JSON file."""
    with open(path, "r") as f:
        return json.load(f)


def save_pickle(obj: Any, path: Path) -> None:
    """Save object as pickle."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(obj, f)
    logger.debug(f"Saved pickle to {path}")


def load_pickle(path: Path) -> Any:
    """Load pickle file."""
    with open(path, "rb") as f:
        return pickle.load(f)


def compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: Optional[np.ndarray] = None,
) -> Dict[str, float]:
    """Compute classification metrics."""
    from sklearn.metrics import (
        accuracy_score,
        precision_score,
        recall_score,
        f1_score,
        roc_auc_score,
        log_loss,
    )

    metrics = {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, average="weighted", zero_division=0),
        "recall": recall_score(y_true, y_pred, average="weighted", zero_division=0),
        "f1": f1_score(y_true, y_pred, average="weighted", zero_division=0),
    }

    if y_proba is not None:
        try:
            if y_proba.shape[1] == 2:
                metrics["roc_auc"] = roc_auc_score(y_true, y_proba[:, 1])
                metrics["log_loss"] = log_loss(y_true, y_proba)
            else:
                metrics["roc_auc"] = roc_auc_score(y_true, y_proba, multi_class="ovr")
                metrics["log_loss"] = log_loss(y_true, y_proba)
        except Exception:
            pass

    return metrics


def format_bytes(bytes_: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if bytes_ < 1024:
            return f"{bytes_:.1f} {unit}"
        bytes_ /= 1024
    return f"{bytes_:.1f} PB"


def format_duration(seconds: float) -> str:
    """Format duration as human-readable string."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        return f"{seconds/60:.1f}m"
    else:
        return f"{seconds/3600:.1f}h"


def get_memory_usage() -> Dict[str, Union[int, float]]:
    """Get current process memory usage."""
    import psutil
    process = psutil.Process(os.getpid())
    mem = process.memory_info()
    return {
        "rss_bytes": mem.rss,
        "vms_bytes": mem.vms,
        "rss_mb": mem.rss / 1024 / 1024,
        "vms_mb": mem.vms / 1024 / 1024,
    }


def validate_input_shape(X: np.ndarray, expected_features: int) -> bool:
    """Validate input array shape."""
    if X.ndim == 1:
        X = X.reshape(1, -1)
    return X.shape[1] == expected_features


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safe division with default for zero denominator."""
    return numerator / denominator if denominator != 0 else default


def chunk_list(lst: List[Any], chunk_size: int) -> Generator[List[Any], None, None]:
    """Yield successive chunks from list."""
    for i in range(0, len(lst), chunk_size):
        yield lst[i:i + chunk_size]


def retry_with_backoff(
    func,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: tuple = (Exception,),
) -> Any:
    """Retry function with exponential backoff."""
    for attempt in range(max_retries):
        try:
            return func()
        except exceptions as e:
            if attempt == max_retries - 1:
                raise
            delay = min(base_delay * (2 ** attempt), max_delay)
            logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {delay}s...")
            time.sleep(delay)


class MetricsTracker:
    """Track metrics during training/inference."""

    def __init__(self):
        self.metrics: Dict[str, List[float]] = {}
        self.counts: Dict[str, int] = {}

    def update(self, key: str, value: float) -> None:
        if key not in self.metrics:
            self.metrics[key] = []
            self.counts[key] = 0
        self.metrics[key].append(value)
        self.counts[key] += 1

    def get_latest(self, key: str) -> Optional[float]:
        return self.metrics.get(key, [None])[-1] if key in self.metrics else None

    def get_average(self, key: str) -> Optional[float]:
        values = self.metrics.get(key, [])
        return sum(values) / len(values) if values else None

    def get_summary(self) -> Dict[str, Dict[str, float]]:
        summary = {}
        for key, values in self.metrics.items():
            if values:
                summary[key] = {
                    "count": len(values),
                    "latest": values[-1],
                    "average": sum(values) / len(values),
                    "min": min(values),
                    "max": max(values),
                }
        return summary

    def reset(self) -> None:
        self.metrics.clear()
        self.counts.clear()
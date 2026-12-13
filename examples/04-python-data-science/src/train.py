"""Training pipeline with MLflow tracking support."""
import argparse
import logging
import sys
from pathlib import Path
from typing import Tuple, Optional

import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
)

from config import settings
from model import get_model, ModelWrapper

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def generate_data(
    n_samples: int = 10000,
    n_features: int = 20,
    n_informative: int = 15,
    n_classes: int = 2,
    random_state: int = 42,
) -> Tuple[np.ndarray, np.ndarray]:
    """Generate synthetic classification data."""
    logger.info(f"Generating synthetic data: {n_samples} samples, {n_features} features")
    X, y = make_classification(
        n_samples=n_samples,
        n_features=n_features,
        n_informative=n_informative,
        n_redundant=n_features - n_informative,
        n_classes=n_classes,
        n_clusters_per_class=1,
        weights=None,
        flip_y=0.01,
        class_sep=1.0,
        random_state=random_state,
    )
    return X, y


def load_data(data_dir: Path) -> Tuple[np.ndarray, np.ndarray]:
    """Load data from disk (replace with actual data loading)."""
    train_path = data_dir / "train.npz"
    if train_path.exists():
        logger.info(f"Loading data from {train_path}")
        data = np.load(train_path)
        return data["X"], data["y"]
    else:
        logger.info("No data file found, generating synthetic data")
        return generate_data(
            n_samples=10000,
            n_features=settings.n_features,
            n_classes=settings.n_classes,
            random_state=settings.seed,
        )


def save_data(X: np.ndarray, y: np.ndarray, data_dir: Path) -> None:
    """Save data to disk for reproducibility."""
    data_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(data_dir / "train.npz", X=X, y=y)
    logger.info(f"Data saved to {data_dir / 'train.npz'}")


def split_data(
    X: np.ndarray,
    y: np.ndarray,
    train_split: float = 0.8,
    val_split: float = 0.1,
    test_split: float = 0.1,
    random_state: int = 42,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split data into train/val/test sets."""
    assert abs(train_split + val_split + test_split - 1.0) < 1e-6

    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, train_size=train_split, random_state=random_state, stratify=y
    )

    val_ratio = val_split / (val_split + test_split)
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, train_size=val_ratio, random_state=random_state, stratify=y_temp
    )

    logger.info(f"Data split: train={len(X_train)}, val={len(X_val)}, test={len(X_test)}")
    return X_train, X_val, X_test, y_train, y_val, y_test


def train_model(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: Optional[np.ndarray] = None,
    y_val: Optional[np.ndarray] = None,
    model_type: str = "sklearn",
    **model_kwargs,
) -> ModelWrapper:
    """Train the model."""
    logger.info(f"Training {model_type} model...")
    model = get_model(model_type, **model_kwargs)
    model.model.fit(X_train, y_train)

    if X_val is not None and y_val is not None:
        val_preds = model.predict(X_val)
        val_acc = accuracy_score(y_val, val_preds)
        logger.info(f"Validation accuracy: {val_acc:.4f}")

    return model


def evaluate_model(
    model: ModelWrapper,
    X_test: np.ndarray,
    y_test: np.ndarray,
) -> dict:
    """Evaluate model on test set."""
    logger.info("Evaluating model on test set...")
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)

    metrics = {
        "accuracy": accuracy_score(y_test, y_pred),
        "precision": precision_score(y_test, y_pred, average="weighted", zero_division=0),
        "recall": recall_score(y_test, y_pred, average="weighted", zero_division=0),
        "f1": f1_score(y_test, y_pred, average="weighted", zero_division=0),
    }

    logger.info(f"Test metrics: {metrics}")
    logger.info(f"\nClassification Report:\n{classification_report(y_test, y_pred)}")
    logger.info(f"\nConfusion Matrix:\n{confusion_matrix(y_test, y_pred)}")

    return metrics


def save_model(model: ModelWrapper, path: Path) -> None:
    """Save trained model."""
    logger.info(f"Saving model to {path}")
    model.save(path)
    logger.info("Model saved successfully")


def main(args: argparse.Namespace) -> int:
    """Main training function."""
    logger.info("=" * 50)
    logger.info("Starting training pipeline")
    logger.info(f"Settings: {settings.model_dump()}")
    logger.info("=" * 50)

    # Set random seeds
    np.random.seed(settings.seed)

    # Load or generate data
    X, y = load_data(settings.data_dir)

    # Save data for reproducibility (if generated)
    if not (settings.data_dir / "train.npz").exists():
        save_data(X, y, settings.data_dir)

    # Split data
    X_train, X_val, X_test, y_train, y_val, y_test = split_data(
        X, y,
        train_split=settings.train_split,
        val_split=settings.val_split,
        test_split=settings.test_split,
        random_state=settings.seed,
    )

    # Train model
    model = train_model(
        X_train, y_train,
        X_val, y_val,
        model_type=settings.model_type,
        model_name="random_forest",
        use_scaler=True,
    )

    # Evaluate
    metrics = evaluate_model(model, X_test, y_test)

    # Save model
    save_model(model, settings.model_path)

    # Log metrics summary
    logger.info("=" * 50)
    logger.info("Training completed successfully!")
    logger.info(f"Final metrics: {metrics}")
    logger.info("=" * 50)

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train ML model")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--device", type=str, default="cpu")
    parser.add_argument("--model-type", type=str, default="sklearn", choices=["sklearn", "pytorch"])
    parser.add_argument("--data-dir", type=str, default="/app/data")
    parser.add_argument("--model-path", type=str, default="/app/models/model.pkl")
    args = parser.parse_args()

    # Override settings from CLI
    if args.data_dir:
        settings.data_dir = Path(args.data_dir)
    if args.model_path:
        settings.model_path = Path(args.model_path)
    if args.model_type:
        settings.model_type = args.model_type

    sys.exit(main(args))
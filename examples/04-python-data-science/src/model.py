"""Model definitions supporting sklearn, PyTorch, and TensorFlow."""
import pickle
import json
from pathlib import Path
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
import numpy as np
from sklearn.base import BaseEstimator
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class ModelWrapper(ABC):
    """Abstract base class for model wrappers."""

    @abstractmethod
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Make predictions."""
        pass

    @abstractmethod
    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Predict class probabilities."""
        pass

    @abstractmethod
    def save(self, path: Path) -> None:
        """Save model to disk."""
        pass

    @classmethod
    @abstractmethod
    def load(cls, path: Path) -> "ModelWrapper":
        """Load model from disk."""
        pass

    @property
    @abstractmethod
    def model_info(self) -> Dict[str, Any]:
        """Return model metadata."""
        pass


class SklearnModel(ModelWrapper):
    """Wrapper for scikit-learn models."""

    def __init__(
        self,
        model: Optional[BaseEstimator] = None,
        model_name: str = "random_forest",
        use_scaler: bool = True,
    ):
        self.model_name = model_name
        self.use_scaler = use_scaler

        if model is not None:
            self.model = model
        elif model_name == "random_forest":
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=42,
                n_jobs=-1,
            )
        elif model_name == "logistic_regression":
            self.model = LogisticRegression(
                max_iter=1000,
                random_state=42,
                n_jobs=-1,
            )
        else:
            raise ValueError(f"Unknown model: {model_name}")

        if use_scaler:
            self.model = Pipeline([
                ("scaler", StandardScaler()),
                ("classifier", self.model),
            ])

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        if hasattr(self.model, "predict_proba"):
            return self.model.predict_proba(X)
        # Fallback for models without predict_proba
        probs = np.zeros((X.shape[0], 2))
        preds = self.predict(X)
        probs[np.arange(len(preds)), preds] = 1.0
        return probs

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        metadata = {
            "model_name": self.model_name,
            "use_scaler": self.use_scaler,
            "model_type": "sklearn",
            "sklearn_version": __import__("sklearn").__version__,
        }
        with open(path, "wb") as f:
            pickle.dump({"model": self.model, "metadata": metadata}, f)
        # Save metadata separately for inspection
        with open(path.with_suffix(".json"), "w") as f:
            json.dump(metadata, f, indent=2)

    @classmethod
    def load(cls, path: Path) -> "SklearnModel":
        with open(path, "rb") as f:
            data = pickle.load(f)
        # Don't wrap in new pipeline if model is already a Pipeline
        use_scaler = not isinstance(data["model"], Pipeline)
        wrapper = cls(model=data["model"], model_name=data["metadata"]["model_name"], use_scaler=use_scaler)
        return wrapper

    @property
    def model_info(self) -> Dict[str, Any]:
        return {
            "type": "sklearn",
            "name": self.model_name,
            "use_scaler": self.use_scaler,
            "n_features": getattr(self.model, "n_features_in_", None),
        }


class TorchModel(ModelWrapper):
    """Wrapper for PyTorch models (for GPU variant)."""

    def __init__(self, model=None, input_dim: int = 20, n_classes: int = 2):
        import torch
        import torch.nn as nn

        self.input_dim = input_dim
        self.n_classes = n_classes
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        if model is not None:
            self.model = model
        else:
            self.model = nn.Sequential(
                nn.Linear(input_dim, 128),
                nn.ReLU(),
                nn.Dropout(0.3),
                nn.Linear(128, 64),
                nn.ReLU(),
                nn.Dropout(0.2),
                nn.Linear(64, n_classes),
            )
        self.model.to(self.device)
        self.model.eval()

    def predict(self, X: np.ndarray) -> np.ndarray:
        import torch
        with torch.no_grad():
            X_tensor = torch.FloatTensor(X).to(self.device)
            logits = self.model(X_tensor)
            return logits.argmax(dim=1).cpu().numpy()

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        import torch
        with torch.no_grad():
            X_tensor = torch.FloatTensor(X).to(self.device)
            logits = self.model(X_tensor)
            probs = torch.softmax(logits, dim=1)
            return probs.cpu().numpy()

    def save(self, path: Path) -> None:
        import torch
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            "model_state_dict": self.model.state_dict(),
            "input_dim": self.input_dim,
            "n_classes": self.n_classes,
        }, path)

    @classmethod
    def load(cls, path: Path) -> "TorchModel":
        import torch
        checkpoint = torch.load(path, map_location="cpu")
        wrapper = cls(input_dim=checkpoint["input_dim"], n_classes=checkpoint["n_classes"])
        wrapper.model.load_state_dict(checkpoint["model_state_dict"])
        wrapper.model.eval()
        return wrapper

    @property
    def model_info(self) -> Dict[str, Any]:
        return {
            "type": "pytorch",
            "input_dim": self.input_dim,
            "n_classes": self.n_classes,
            "device": str(self.device),
        }


def get_model(model_type: str = "sklearn", **kwargs) -> ModelWrapper:
    """Factory function to create model wrapper."""
    if model_type == "sklearn":
        return SklearnModel(**kwargs)
    elif model_type in ("pytorch", "torch"):
        return TorchModel(**kwargs)
    else:
        raise ValueError(f"Unknown model type: {model_type}")
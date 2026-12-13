"""Tests for model module."""
import pytest
import numpy as np
from pathlib import Path
import tempfile
import shutil

from model import SklearnModel, get_model, ModelWrapper


class TestSklearnModel:
    """Test scikit-learn model wrapper."""

    def test_init_default(self):
        """Test default initialization."""
        model = SklearnModel()
        assert model.model is not None
        assert model.model_name == "random_forest"
        assert model.use_scaler is True

    def test_init_custom(self):
        """Test custom initialization."""
        model = SklearnModel(model_name="logistic_regression", use_scaler=False)
        assert model.model_name == "logistic_regression"
        assert model.use_scaler is False

    def test_predict_shape(self):
        """Test prediction output shape."""
        model = SklearnModel()
        X = np.random.randn(10, 5)
        preds = model.predict(X)
        assert preds.shape == (10,)
        assert preds.dtype in (np.int64, np.int32)

    def test_predict_proba_shape(self):
        """Test probability output shape."""
        model = SklearnModel()
        X = np.random.randn(10, 5)
        probs = model.predict_proba(X)
        assert probs.shape == (10, 2)
        assert np.allclose(probs.sum(axis=1), 1.0)

    def test_save_load(self):
        """Test model save and load."""
        model = SklearnModel()
        X = np.random.randn(20, 5)
        y = np.random.randint(0, 2, 20)
        model.model.fit(X, y)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_model.pkl"
            model.save(path)
            assert path.exists()
            assert path.with_suffix(".json").exists()

            loaded = SklearnModel.load(path)
            assert isinstance(loaded, SklearnModel)
            assert loaded.model_name == model.model_name

            # Test predictions match
            X_test = np.random.randn(5, 5)
            np.testing.assert_array_equal(
                model.predict(X_test),
                loaded.predict(X_test)
            )

    def test_model_info(self):
        """Test model info property."""
        model = SklearnModel(model_name="test_model")
        info = model.model_info
        assert info["type"] == "sklearn"
        assert info["name"] == "test_model"
        assert info["use_scaler"] is True


class TestGetModel:
    """Test model factory function."""

    def test_get_sklearn_model(self):
        """Test getting sklearn model."""
        model = get_model("sklearn")
        assert isinstance(model, SklearnModel)

    def test_get_pytorch_model(self):
        """Test getting pytorch model (if available)."""
        try:
            import torch
            model = get_model("pytorch", input_dim=10, n_classes=3)
            assert hasattr(model, "model")
        except ImportError:
            pytest.skip("PyTorch not installed")

    def test_invalid_model_type(self):
        """Test invalid model type raises error."""
        with pytest.raises(ValueError):
            get_model("invalid_type")


class TestModelInterface:
    """Test ModelWrapper abstract interface."""

    def test_abstract_methods(self):
        """Test that abstract methods are enforced."""
        with pytest.raises(TypeError):
            ModelWrapper()  # Should fail - abstract class
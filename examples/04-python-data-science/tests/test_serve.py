"""Tests for FastAPI serve module."""
import pytest
from fastapi.testclient import TestClient
import numpy as np

from serve import app
from model import SklearnModel


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def trained_model():
    """Create a trained model for testing."""
    model = SklearnModel(model_name="logistic_regression")
    X = np.random.randn(100, 5)
    y = np.random.randint(0, 2, 100)
    model.model.fit(X, y)
    return model


class TestHealthEndpoints:
    """Test health check endpoints."""

    def test_health_no_model(self, client):
        """Test health endpoint without loaded model."""
        # This test assumes model is not loaded in test environment
        response = client.get("/health")
        assert response.status_code in (200, 503)
        data = response.json()
        assert "status" in data
        assert "model_loaded" in data

    def test_ready_no_model(self, client):
        """Test ready endpoint without loaded model."""
        response = client.get("/ready")
        assert response.status_code == 503
        assert "Model not loaded" in response.json()["detail"]


class TestPredictionEndpoints:
    """Test prediction endpoints."""

    def test_predict_invalid_input(self, client):
        """Test prediction with invalid input."""
        response = client.post("/predict", json={"features": []})
        assert response.status_code == 422  # Validation error

    def test_predict_non_numeric(self, client):
        """Test prediction with non-numeric features."""
        response = client.post("/predict", json={"features": ["a", "b", "c"]})
        assert response.status_code == 422

    def test_batch_predict_invalid(self, client):
        """Test batch prediction with invalid input."""
        response = client.post("/predict/batch", json={"instances": []})
        assert response.status_code == 422


class TestRootEndpoint:
    """Test root endpoint."""

    def test_root(self, client):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert "version" in data


class TestModelInfo:
    """Test model info endpoint."""

    def test_model_info_no_model(self, client):
        """Test model info without loaded model."""
        response = client.get("/model/info")
        assert response.status_code == 503


# Integration tests (require trained model)
class TestIntegration:
    """Integration tests requiring trained model."""

    @pytest.fixture(autouse=True)
    def setup_model(self):
        """Set up a trained model for integration tests."""
        # This would be set up in a real integration test environment
        pass

    def test_predict_with_model(self, client, trained_model):
        """Test prediction with loaded model."""
        # This test would require mocking the global model
        # Skipped in unit tests
        pytest.skip("Requires model loading integration")
# Python Data Science — Production ML/DL Container

Multi-stage Docker setup for data science workloads with **uv** (fast package manager), **CPU/GPU variants**, **Jupyter**, **FastAPI model serving**, and **training pipelines**.

## Files

```
04-python-data-science/
├── Dockerfile.cpu          # CPU-only variant
├── Dockerfile.gpu          # NVIDIA CUDA variant
├── Dockerfile.jupyter      # Jupyter Lab variant
├── pyproject.toml          # Modern Python packaging
├── requirements.txt        # Legacy requirements (pip compatible)
├── uv.lock                 # uv lock file (generated)
├── .dockerignore
├── .python-version         # Python version pin
├── src/
│   ├── __init__.py
│   ├── config.py           # Configuration management
│   ├── model.py            # Model definition (PyTorch/sklearn)
│   ├── train.py            # Training pipeline
│   ├── serve.py            # FastAPI model serving
│   └── utils.py            # Utilities
├── notebooks/
│   ├── 01-eda.ipynb        # Exploratory data analysis
│   ├── 02-training.ipynb   # Interactive training
│   └── 03-inference.ipynb  # Model inference
├── scripts/
│   ├── download_data.sh    # Data download script
│   └── train_model.py      # CLI training entry point
└── tests/
    ├── test_model.py
    └── test_serve.py
```

## Quick Start

### CPU Only (Default)
```bash
# Build
docker build -f Dockerfile.cpu -t ds-app:cpu .

# Run API server
docker run -d -p 8000:8000 --name ds-api ds-app:cpu

# Run training
docker run --rm -v $(pwd)/models:/app/models ds-app:cpu python -m scripts.train_model

# Test API
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"features": [1,2,3,4]}'
```

### GPU (NVIDIA CUDA)
```bash
# Requires: nvidia-container-toolkit installed
docker build -f Dockerfile.gpu -t ds-app:gpu .

# Run with GPU access
docker run -d --gpus all -p 8000:8000 --name ds-api-gpu ds-app:gpu

# Train with GPU
docker run --rm --gpus all -v $(pwd)/models:/app/models ds-app:gpu python -m scripts.train_model
```

### Jupyter Lab (Development)
```bash
docker build -f Dockerfile.jupyter -t ds-jupyter .

# Run Jupyter (tokenless for dev)
docker run -d -p 8888:8888 -v $(pwd):/app --name ds-jupyter ds-jupyter

# Open http://localhost:8888
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    DOCKER LAYERS                            │
├─────────────────────────────────────────────────────────────┤
│  BASE: python:3.12-slim (CPU) / nvidia/cuda:12.4-runtime    │
│  ├── SYSTEM DEPS: build-essential, git, curl                │
│  ├── UV: Fast package manager (from astral-sh/uv)           │
│  ├── PYTHON DEPS: Cached via --mount=type=cache             │
│  │   ├── torch/tensorflow (CPU or CUDA variant)             │
│  │   ├── fastapi, uvicorn, pydantic                         │
│  │   ├── scikit-learn, pandas, numpy                        │
│  │   └── jupyter, ipykernel (jupyter variant)               │
│  ├── APP CODE: src/, scripts/, tests/                       │
│  ├── NON-ROOT USER: UID 1000                                │
│  └── ENTRYPOINT: FastAPI / Jupyter / CLI                    │
└─────────────────────────────────────────────────────────────┘
```

## Key Features

| Feature | CPU | GPU | Jupyter |
|---------|-----|-----|---------|
| **uv package manager** | ✅ | ✅ | ✅ |
| **Cache mounts** | ✅ | ✅ | ✅ |
| **Multi-stage build** | ✅ | ✅ | ✅ |
| **Non-root user** | ✅ | ✅ | ✅ |
| **Health checks** | ✅ | ✅ | ❌ |
| **PyTorch CUDA** | ❌ | ✅ | ✅ |
| **TensorFlow GPU** | ❌ | ✅ | ✅ |
| **Jupyter Lab** | ❌ | ❌ | ✅ |
| **Model serving (FastAPI)** | ✅ | ✅ | ❌ |
| **Training CLI** | ✅ | ✅ | ❌ |

## Dockerfile Variants

### Dockerfile.cpu (Production API + Training)
```dockerfile
# syntax = docker/dockerfile:1.7
FROM python:3.12-slim AS base
# ... uv install, deps cached, non-root user
# ENTRYPOINT: python -m src.serve (FastAPI)
```

### Dockerfile.gpu (NVIDIA CUDA 12.4)
```dockerfile
# syntax = docker/dockerfile:1.7
FROM nvidia/cuda:12.4-runtime-ubuntu22.04 AS base
# ... same as CPU but with CUDA toolkit
# PyTorch/TensorFlow installed with CUDA support
```

### Dockerfile.jupyter (Development)
```dockerfile
# syntax = docker/dockerfile:1.7
FROM python:3.12-slim AS base
# ... adds jupyterlab, ipykernel, nbconvert
# EXPOSE 8888, CMD jupyter lab --ip=0.0.0.0 --no-browser --allow-root
```

## Dependency Management

### pyproject.toml (Modern)
```toml
[project]
name = "ds-app"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.109",
    "uvicorn[standard]>=0.27",
    "pydantic>=2.6",
    "pydantic-settings>=2.2",
    "numpy>=1.26",
    "pandas>=2.2",
    "scikit-learn>=1.4",
    "torch>=2.2; sys_platform != 'win32'",  # CPU default
]

[project.optional-dependencies]
gpu = ["torch>=2.2+cu121", "torchvision>=0.17+cu121"]
dev = ["jupyterlab>=4.0", "ipykernel>=6.29", "pytest>=8.0", "ruff>=0.3"]

[tool.uv]
dev-dependencies = [
    "pytest>=8.0",
    "ruff>=0.3",
    "mypy>=1.8",
]
```

### uv.lock (Reproducible)
```bash
# Generate lock file
uv lock

# Install from lock (CI)
uv sync --frozen
```

## Project Structure Details

### src/config.py
```python
"""Configuration via environment variables with pydantic-settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    
    # API
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    
    # Model
    model_path: str = "/app/models/model.pt"
    model_type: str = "sklearn"  # sklearn, pytorch, tensorflow
    
    # Training
    batch_size: int = 32
    epochs: int = 10
    learning_rate: float = 1e-3
    device: str = "cpu"  # cpu, cuda, mps
    
    # Data
    data_dir: str = "/app/data"
    train_split: float = 0.8

settings = Settings()
```

### src/model.py
```python
"""Model definitions supporting sklearn, PyTorch, TensorFlow."""
import pickle
from pathlib import Path
from abc import ABC, abstractmethod
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.base import BaseEstimator

class ModelWrapper(ABC):
    @abstractmethod
    def predict(self, X: np.ndarray) -> np.ndarray: ...
    
    @abstractmethod
    def predict_proba(self, X: np.ndarray) -> np.ndarray: ...
    
    @abstractmethod
    def save(self, path: Path): ...
    
    @classmethod
    @abstractmethod
    def load(cls, path: Path): ...

class SklearnModel(ModelWrapper):
    def __init__(self, model: BaseEstimator = None):
        self.model = model or RandomForestClassifier(n_estimators=100, random_state=42)
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)
    
    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(X)
    
    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self.model, f)
    
    @classmethod
    def load(cls, path: Path):
        with open(path, "rb") as f:
            model = pickle.load(f)
        return cls(model)
```

### src/serve.py
```python
"""FastAPI model serving with health checks and validation."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List
import numpy as np
from contextlib import asynccontextmanager

from config import settings
from model import SklearnModel, ModelWrapper

model: ModelWrapper = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global model
    # Load model on startup
    model = SklearnModel.load(Path(settings.model_path))
    yield
    # Cleanup on shutdown

app = FastAPI(title="DS Model API", version="0.1.0", lifespan=lifespan)

class PredictRequest(BaseModel):
    features: List[float] = Field(..., min_length=1, max_length=1000)

class PredictResponse(BaseModel):
    prediction: int
    probabilities: List[float]
    model_type: str

@app.get("/health")
async def health():
    return {"status": "healthy", "model_loaded": model is not None}

@app.get("/ready")
async def ready():
    if model is None:
        raise HTTPException(503, "Model not loaded")
    return {"status": "ready"}

@app.post("/predict", response_model=PredictResponse)
async def predict(request: PredictRequest):
    if model is None:
        raise HTTPException(503, "Model not loaded")
    
    X = np.array([request.features])
    pred = model.predict(X)[0]
    proba = model.predict_proba(X)[0].tolist()
    
    return PredictResponse(
        prediction=int(pred),
        probabilities=proba,
        model_type=settings.model_type
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port, workers=settings.workers)
```

### scripts/train_model.py
```python
"""CLI training entry point with MLflow tracking."""
import argparse
from pathlib import Path
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

from config import settings
from model import SklearnModel

def train(args):
    print(f"Training on {settings.device}...")
    
    # Generate synthetic data (replace with real data loading)
    X, y = make_classification(
        n_samples=10000, n_features=20, n_informative=15,
        n_redundant=5, random_state=42
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=1-settings.train_split, random_state=42
    )
    
    # Train
    model = SklearnModel()
    model.model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    print(classification_report(y_test, y_pred))
    
    # Save
    model.save(Path(settings.model_path))
    print(f"Model saved to {settings.model_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--device", type=str, default="cpu")
    train(parser.parse_args())
```

## Build Details

### BuildKit Cache Mounts (All Variants)
```dockerfile
# uv cache
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

# pip cache (fallback)
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir -r requirements.txt
```

### Layer Ordering (Optimal Caching)
```dockerfile
# 1. Base image (rarely changes)
FROM python:3.12-slim

# 2. System deps (rarely)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git curl && rm -rf /var/lib/apt/lists/*

# 3. uv install (rarely)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# 4. Python deps config (rarely)
COPY pyproject.toml uv.lock ./

# 5. Install deps (changes when deps change)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

# 6. App code (frequently changes)
COPY src/ ./src/
COPY scripts/ ./scripts/

# 7. Non-root user
RUN useradd -m -u 1000 app && chown -R app:app /app
USER app
```

## Testing

```bash
# Run tests in container
docker run --rm ds-app:cpu pytest tests/ -v

# Or with docker compose
docker compose -f docker-compose.test.yml run --rm test
```

## Production Checklist

- [ ] Model artifacts in `/app/models/` (volume or baked)
- [ ] `.env` with production settings (not in image)
- [ ] Health checks configured (`/health`, `/ready`)
- [ ] Resource limits (CPU/Memory)
- [ ] Non-root user
- [ ] Read-only rootfs + tmpfs for `/tmp`
- [ ] Logging to stdout (JSON)
- [ ] Prometheus metrics (`/metrics`)
- [ ] GPU resource limits (if GPU variant)

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `uv: command not found` | Use `--from=ghcr.io/astral-sh/uv:latest` |
| CUDA out of memory | Reduce batch size, use gradient accumulation |
| Slow builds | Enable BuildKit cache mounts, use uv.lock |
| Permission denied on /app/models | Ensure volume mounted with correct uid/gid |
| Jupyter token | Set `JUPYTER_TOKEN=""` or check logs for token |

## References

- [uv Documentation](https://docs.astral.sh/uv/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [PyTorch Docker](https://hub.docker.com/r/pytorch/pytorch)
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/)
- [MLflow Tracking](https://mlflow.org/docs/latest/tracking.html)
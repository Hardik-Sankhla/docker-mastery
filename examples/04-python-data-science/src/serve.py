"""FastAPI model serving with health checks, validation, and monitoring."""
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from config import settings
from model import get_model, ModelWrapper

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global model instance
model: Optional[ModelWrapper] = None
model_load_time: float = 0.0
request_count: int = 0
error_count: int = 0


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global model, model_load_time

    # Startup
    logger.info("Starting application...")
    start_time = time.time()

    try:
        model = get_model(
            model_type=settings.model_type,
            model_name="random_forest",
            use_scaler=True,
        )
        model = model.__class__.load(settings.model_path)
        model_load_time = time.time() - start_time
        logger.info(f"Model loaded in {model_load_time:.3f}s from {settings.model_path}")
        logger.info(f"Model info: {model.model_info}")
    except FileNotFoundError:
        logger.warning(f"Model file not found at {settings.model_path}. Run training first.")
        model = None
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        model = None

    logger.info("Application startup complete")
    yield

    # Shutdown
    logger.info("Shutting down application...")


app = FastAPI(
    title="Data Science Model API",
    description="Production-ready ML model serving with FastAPI",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response models
class PredictRequest(BaseModel):
    features: List[float] = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Input features for prediction",
    )

    @field_validator("features")
    @classmethod
    def validate_features(cls, v: List[float]) -> List[float]:
        if not v:
            raise ValueError("Features list cannot be empty")
        if any(not isinstance(x, (int, float)) for x in v):
            raise ValueError("All features must be numeric")
        return v


class BatchPredictRequest(BaseModel):
    instances: List[List[float]] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Batch of feature vectors",
    )


class PredictResponse(BaseModel):
    prediction: int = Field(..., description="Predicted class label")
    probabilities: List[float] = Field(..., description="Class probabilities")
    model_type: str = Field(..., description="Model type")
    latency_ms: float = Field(..., description="Inference latency in milliseconds")


class BatchPredictResponse(BaseModel):
    predictions: List[PredictResponse]
    batch_size: int
    total_latency_ms: float


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_info: Optional[dict] = None
    uptime_seconds: float
    request_count: int
    error_count: int


class ReadyResponse(BaseModel):
    status: str
    model_loaded: bool


# Middleware for request tracking
@app.middleware("http")
async def track_requests(request: Request, call_next):
    global request_count, error_count
    request_count += 1
    start_time = time.time()

    try:
        response = await call_next(request)
        return response
    except Exception as e:
        error_count += 1
        logger.error(f"Request failed: {e}")
        raise
    finally:
        # Could add latency tracking here
        pass


# Health endpoints
@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health():
    """Liveness probe - returns service status."""
    return HealthResponse(
        status="healthy" if model is not None else "degraded",
        model_loaded=model is not None,
        model_info=model.model_info if model else None,
        uptime_seconds=time.time() - (time.time() - model_load_time) if model else 0,
        request_count=request_count,
        error_count=error_count,
    )


@app.get("/ready", response_model=ReadyResponse, tags=["Health"])
async def ready():
    """Readiness probe - returns whether service can handle requests."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return ReadyResponse(status="ready", model_loaded=True)


# Prediction endpoints
@app.post("/predict", response_model=PredictResponse, tags=["Prediction"])
async def predict(request: PredictRequest):
    """Single prediction endpoint."""
    global error_count

    if model is None:
        error_count += 1
        raise HTTPException(status_code=503, detail="Model not loaded")

    try:
        start_time = time.time()
        X = np.array([request.features])

        # Validate input dimensions
        if hasattr(model, "model_info") and model.model_info.get("n_features"):
            expected = model.model_info["n_features"]
            if X.shape[1] != expected:
                raise HTTPException(
                    status_code=400,
                    detail=f"Expected {expected} features, got {X.shape[1]}",
                )

        pred = model.predict(X)[0]
        proba = model.predict_proba(X)[0].tolist()
        latency = (time.time() - start_time) * 1000

        return PredictResponse(
            prediction=int(pred),
            probabilities=proba,
            model_type=settings.model_type,
            latency_ms=latency,
        )

    except HTTPException:
        raise
    except Exception as e:
        error_count += 1
        logger.error(f"Prediction error: {e}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@app.post("/predict/batch", response_model=BatchPredictResponse, tags=["Prediction"])
async def predict_batch(request: BatchPredictRequest):
    """Batch prediction endpoint."""
    global error_count

    if model is None:
        error_count += 1
        raise HTTPException(status_code=503, detail="Model not loaded")

    try:
        start_time = time.time()
        X = np.array(request.instances)

        # Validate
        if X.ndim != 2:
            raise HTTPException(status_code=400, detail="Instances must be 2D array")

        if hasattr(model, "model_info") and model.model_info.get("n_features"):
            expected = model.model_info["n_features"]
            if X.shape[1] != expected:
                raise HTTPException(
                    status_code=400,
                    detail=f"Expected {expected} features, got {X.shape[1]}",
                )

        preds = model.predict(X)
        probas = model.predict_proba(X)
        total_latency = (time.time() - start_time) * 1000

        responses = []
        for i, (pred, proba) in enumerate(zip(preds, probas)):
            responses.append(PredictResponse(
                prediction=int(pred),
                probabilities=proba.tolist(),
                model_type=settings.model_type,
                latency_ms=total_latency / len(preds),
            ))

        return BatchPredictResponse(
            predictions=responses,
            batch_size=len(responses),
            total_latency_ms=total_latency,
        )

    except HTTPException:
        raise
    except Exception as e:
        error_count += 1
        logger.error(f"Batch prediction error: {e}")
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")


# Model info endpoint
@app.get("/model/info", tags=["Model"])
async def model_info():
    """Get model metadata."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {
        "model_info": model.model_info,
        "model_path": str(settings.model_path),
        "load_time_seconds": model_load_time,
    }


# Metrics endpoint (Prometheus format)
@app.get("/metrics", tags=["Monitoring"])
async def metrics():
    """Prometheus metrics endpoint."""
    if model is None:
        return Response(content="# Model not loaded\n", media_type="text/plain")

    lines = [
        f"model_loaded 1",
        f"model_load_time_seconds {model_load_time}",
        f"request_count {request_count}",
        f"error_count {error_count}",
        f"model_type{{type=\"{settings.model_type}\"}} 1",
    ]

    if hasattr(model, "model_info"):
        for key, value in model.model_info.items():
            if isinstance(value, (int, float)):
                lines.append(f"model_{key} {value}")

    return Response(content="\n".join(lines) + "\n", media_type="text/plain")


# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    return {
        "service": "Data Science Model API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "ready": "/ready",
        "predict": "/predict",
        "batch_predict": "/predict/batch",
        "metrics": "/metrics",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "serve:app",
        host=settings.host,
        port=settings.port,
        workers=settings.workers,
        reload=settings.reload,
        log_level=settings.log_level.lower(),
    )
"""Configuration management using pydantic-settings."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # API Server
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    reload: bool = False

    # Model
    model_path: Path = Path("/app/models/model.pkl")
    model_type: str = "sklearn"  # sklearn, pytorch, tensorflow
    model_name: str = "classifier"

    # Training
    batch_size: int = 32
    epochs: int = 10
    learning_rate: float = 1e-3
    device: str = "cpu"  # cpu, cuda, mps
    seed: int = 42

    # Data
    data_dir: Path = Path("/app/data")
    train_split: float = 0.8
    val_split: float = 0.1
    test_split: float = 0.1

    # Features
    n_features: int = 20
    n_classes: int = 2
    target_column: str = "target"

    # MLflow (optional)
    mlflow_tracking_uri: str = ""
    mlflow_experiment: str = "ds-app"

    # Monitoring
    prometheus_port: int = 9090

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"


settings = Settings()
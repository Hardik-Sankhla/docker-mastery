#!/usr/bin/env python3
"""CLI entry point for model training."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.train import main
import argparse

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

    sys.exit(main(args))
#!/bin/bash
# download_data.sh - Download sample datasets for training

set -euo pipefail

DATA_DIR="${DATA_DIR:-/app/data}"
mkdir -p "$DATA_DIR"

echo "Downloading sample datasets to $DATA_DIR..."

# UCI ML Repository - Adult Income (binary classification)
if [ ! -f "$DATA_DIR/adult.csv" ]; then
    echo "Downloading Adult Income dataset..."
    curl -sL "https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.data" \
        -o "$DATA_DIR/adult.csv"
    # Add column names
    echo "age,workclass,fnlwgt,education,education-num,marital-status,occupation,relationship,race,sex,capital-gain,capital-loss,hours-per-week,native-country,income" \
        | cat - "$DATA_DIR/adult.csv" > "$DATA_DIR/adult.csv.tmp" && mv "$DATA_DIR/adult.csv.tmp" "$DATA_DIR/adult.csv"
fi

# UCI ML Repository - Wine Quality (regression)
if [ ! -f "$DATA_DIR/wine_quality.csv" ]; then
    echo "Downloading Wine Quality dataset..."
    curl -sL "https://archive.ics.uci.edu/ml/machine-learning-databases/wine-quality/winequality-red.csv" \
        -o "$DATA_DIR/wine_quality.csv"
fi

# Synthetic data generation (fallback)
echo "Sample datasets downloaded. Use generate_data() in train.py for synthetic data."

# Kaggle datasets (require authentication)
# Uncomment and set KAGGLE_USERNAME/KAGGLE_KEY to use:
# kaggle datasets download -d uciml/adult-census-income -p "$DATA_DIR"
# kaggle datasets download -d uciml/wine-quality -p "$DATA_DIR"

echo "Done!"
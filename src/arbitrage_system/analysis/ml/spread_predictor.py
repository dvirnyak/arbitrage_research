import numpy as np
import logging
import os
from typing import Tuple, Optional

# Optional import to allow class definition even if TF not installed
try:
    import tensorflow as tf
    from tensorflow.keras.models import Sequential, load_model
    from tensorflow.keras.layers import LSTM, Dense, Dropout
    from tensorflow.keras.optimizers import Adam
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False

logger = logging.getLogger("analysis.ml.spread_predictor")

class SpreadPredictor:
    """
    LSTM-based model for predicting future spread values (Spot vs Futures).
    Implementation based on Chapter 5.1 of the research paper.
    """
    def __init__(self, sequence_length: int = 60, feature_dim: int = 5):
        self.sequence_length = sequence_length
        self.feature_dim = feature_dim
        self.model = None
        
        if not TF_AVAILABLE:
            logger.warning("TensorFlow not found. ML features will be disabled.")

    def build_model(self):
        """
        Constructs the LSTM architecture:
        LSTM(128) -> Dropout -> LSTM(64) -> Dropout -> Dense(32) -> Dense(1)
        """
        if not TF_AVAILABLE: return
        
        model = Sequential([
            LSTM(128, return_sequences=True, input_shape=(self.sequence_length, self.feature_dim)),
            Dropout(0.2),
            LSTM(64, return_sequences=False),
            Dropout(0.2),
            Dense(32, activation='relu'),
            Dense(1) # Output: Predicted Spread
        ])
        
        model.compile(optimizer=Adam(learning_rate=0.001), loss='mse')
        self.model = model
        logger.info("LSTM Model built successfully.")

    def train(self, X_train: np.ndarray, y_train: np.ndarray, 
              X_val: np.ndarray = None, y_val: np.ndarray = None, 
              epochs: int = 20, batch_size: int = 32):
        """
        Trains the model.
        X_train shape: (samples, sequence_length, features)
        y_train shape: (samples,)
        """
        if not TF_AVAILABLE or self.model is None:
            self.build_model()
            if self.model is None: return
            
        history = self.model.fit(
            X_train, y_train,
            validation_data=(X_val, y_val) if X_val is not None else None,
            epochs=epochs,
            batch_size=batch_size,
            verbose=1
        )
        return history

    def predict(self, X: np.ndarray) -> np.ndarray:
        """
        Predicts spread for given input sequences.
        """
        if not TF_AVAILABLE or self.model is None:
            logger.error("Model not available for prediction")
            return np.zeros(len(X))
            
        return self.model.predict(X, verbose=0).flatten()

    def save(self, filepath: str):
        if self.model:
            self.model.save(filepath)
            logger.info(f"Model saved to {filepath}")

    def load(self, filepath: str):
        if not TF_AVAILABLE: return
        if os.path.exists(filepath):
            self.model = load_model(filepath)
            logger.info(f"Model loaded from {filepath}")
        else:
            logger.error(f"Model file not found: {filepath}")

    @staticmethod
    def prepare_data(data: np.ndarray, sequence_length: int) -> Tuple[np.ndarray, np.ndarray]:
        """
        Converts time series data into (X, y) sequences for LSTM.
        data: shape (N, features), where target (spread) is at index 0 or handled separately.
        Here assuming data contains features, and we predict the spread at next step relative to the last feature?
        Or typically: Predict y[t+1] using X[t-seq : t]
        """
        X, y = [], []
        # Assuming target is the first column (index 0)
        for i in range(len(data) - sequence_length):
            X.append(data[i : i + sequence_length])
            y.append(data[i + sequence_length, 0]) # Predict next step spread
            
        return np.array(X), np.array(y)



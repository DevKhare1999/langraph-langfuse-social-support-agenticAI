# ml/components.py
from typing import Any
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

class SkillsJoiner(BaseEstimator, TransformerMixin):
    """Turn list of skills into a whitespace string for TfidfVectorizer."""
    def fit(self, X: pd.Series, y: Any=None):
        return self
    def transform(self, X: pd.Series):
        return X.apply(lambda lst: " ".join(sorted([str(s) for s in (lst or [])]))).values

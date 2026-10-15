import logging
from typing import List
import numpy as np
import hashlib

logger = logging.getLogger(__name__)

_model = None

def get_sentence_transformer_model():
    global _model
    if _model is not None:
        return _model
    try:
        from sentence_transformers import SentenceTransformer
        from app.config import settings
        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
        return _model
    except Exception as e:
        logger.info(f"sentence_transformers not loaded or error: {e}. Using deterministic semantic hash embedding.")
        return None

def fallback_text_embedding(text: str, dim: int = 384) -> List[float]:
    """Generates a deterministic normalized embedding vector from text using n-gram token hashing."""
    vec = np.zeros(dim, dtype=np.float32)
    words = text.lower().split()
    if not words:
        return vec.tolist()
    for word in words:
        # Hash each token into the vector dimensions
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) else -1.0
        vec[idx] += sign
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tolist()

def get_embedding(text: str) -> List[float]:
    """Computes dense vector embedding for input text."""
    if not text or not text.strip():
        return [0.0] * 384

    model = get_sentence_transformer_model()
    if model is not None:
        try:
            emb = model.encode(text, convert_to_numpy=True)
            return emb.tolist()
        except Exception as e:
            logger.warning(f"Embedding computation failed with model: {e}")

    return fallback_text_embedding(text, dim=384)

def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Calculates cosine similarity between two vectors."""
    if not vec_a or not vec_b:
        return 0.0
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))

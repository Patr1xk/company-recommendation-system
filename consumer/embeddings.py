from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "BAAI/bge-small-en-v1.5",
    device="cpu",
)


def embed_description(description):
    if not description or not description.strip():
        return None

    return model.encode(
        description,
        normalize_embeddings=True,
    )
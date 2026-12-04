from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "BAAI/bge-small-en-v1.5",
    device="cpu",
)

descriptions = [
    "Operating coffee shops and cafes",
    "Running a cafe serving coffee and pastries",
    "Manufacturing steel components for construction",
]

vectors = model.encode(
    descriptions,
    normalize_embeddings=True,
)

print("Vector shape:", vectors.shape)

print("Coffee vs cafe:", float(vectors[0] @ vectors[1]))
print("Coffee vs steel:", float(vectors[0] @ vectors[2]))
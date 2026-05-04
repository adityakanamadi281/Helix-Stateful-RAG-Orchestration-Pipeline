"""
RAG ingest CLI.

Usage:
    python -m app.rag.ingest --path docs/
"""

import argparse
import asyncio
import re
import hashlib
from pathlib import Path

import chromadb
import yaml

# Initialize Chroma client
client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection(
    name="helix_docs",
    metadata={"hnsw:space": "cosine"},
)



def chunk_markdown(text: str, chunk_size: int = 512, overlap: int = 64) -> list[str]:
    """
    Simple fixed-size chunking with overlap.
    """
    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]

        if chunk.strip():
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks



def extract_metadata(file_path: Path, text: str):
    """
    Extract YAML frontmatter and return:
    (metadata_dict, cleaned_text_without_frontmatter)
    """

    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)

    if not match:
        return (
            {
                "source": file_path.name,
                "product_area": None,
                "title": file_path.name,
                "tags": [],
            },
            text,
        )

    try:
        metadata = yaml.safe_load(match.group(1)) or {}
    except Exception:
        metadata = {}

    metadata["source"] = file_path.name

    body = text[match.end():]  # remove frontmatter

    return metadata, body



def make_chunk_id(file_path: Path, idx: int) -> str:
    raw = f"{file_path}:{idx}"
    return "chunk_" + hashlib.sha256(raw.encode()).hexdigest()[:12]



async def ingest_directory(docs_path: Path, chunk_size: int, chunk_overlap: int) -> None:
    md_files = list(docs_path.rglob("*.md"))
    print(f"Found {len(md_files)} markdown files in {docs_path}")

    all_ids = []
    all_docs = []
    all_meta = []

    for file_path in md_files:
        raw_text = file_path.read_text(encoding="utf-8")

        metadata, text = extract_metadata(file_path, raw_text)
        chunks = chunk_markdown(text, chunk_size, chunk_overlap)

        print(f"  {file_path.name}: {len(chunks)} chunks")

        for i, chunk in enumerate(chunks):
            chunk_id = make_chunk_id(file_path, i)

            all_ids.append(chunk_id)
            all_docs.append(chunk)
            all_meta.append(metadata)

    # Upsert into Chroma
    if all_ids:
        collection.upsert(
            ids=all_ids,
            documents=all_docs,
            metadatas=all_meta,
        )

    print("Ingest complete.")



def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest docs into the vector store")
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--chunk-size", type=int, default=512)
    parser.add_argument("--chunk-overlap", type=int, default=64)
    args = parser.parse_args()

    asyncio.run(
        ingest_directory(
            args.path,
            args.chunk_size,
            args.chunk_overlap,
        )
    )


if __name__ == "__main__":
    main()



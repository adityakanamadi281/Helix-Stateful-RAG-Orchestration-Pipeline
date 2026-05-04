from dataclasses import dataclass
import chromadb

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection("helix_docs")


@dataclass
class DocChunk:
    chunk_id: str
    score: float
    content: str
    metadata: dict


async def rerank(query: str, chunks: list[DocChunk]) -> list[DocChunk]:
    """
    Keyword overlap reranking.
    """
    scored = []

    for c in chunks:
        # Simple overlap score
        score = len(set(query.lower().split()) & set(c.content.lower().split()))
        scored.append((score, c))

    scored.sort(reverse=True, key=lambda x: x[0])

    return [c for _, c in scored[:3]]


async def search_docs(query: str, k: int = 5, product_area=None):
    results = collection.query(query_texts=[query], n_results=k)

    docs = []
    for i in range(len(results["ids"][0])):
        docs.append(
            DocChunk(
                chunk_id=results["ids"][0][i],
                score=1 - results["distances"][0][i],
                content=results["documents"][0][i],
                metadata=results["metadatas"][0][i],
            )
        )


    reranked = await rerank(query, docs)


    return {
        "result": "\n\n".join(
            f"[{c.chunk_id}] (score={c.score:.2f}): {c.content}"
            for c in reranked
        )
    }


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


async def _retrieve_docs(query: str, k: int = 5) -> list[DocChunk]:
    """Retrieve top-k chunks from the vector store. Returns structured DocChunk list."""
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
    return docs


async def rerank(query: str, chunks: list[DocChunk]) -> list[DocChunk]:
    scored = []
    for c in chunks:
        score = len(set(query.lower().split()) & set(c.content.lower().split()))
        scored.append((score, c))
    scored.sort(reverse=True, key=lambda x: x[0])
    return [c for _, c in scored[:3]]


async def search_docs(query: str, k: int = 5) -> str:
    """
    Search the Helix product documentation and return matching chunks.
    Use this tool for any Helix product or documentation question.
    """
    docs = await _retrieve_docs(query, k)
    reranked = await rerank(query, docs)
    return "\n\n".join(
        f"[{c.chunk_id}] (score={c.score:.2f}, source={c.metadata.get('source', 'unknown')}):\n{c.content}"
        for c in reranked
    )
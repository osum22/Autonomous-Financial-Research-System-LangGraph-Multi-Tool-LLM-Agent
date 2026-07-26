import uuid
from typing import Dict, Any
from memory.vector_db import get_research_collection
from tools.tool_registry import tool_registry


def vector_db_store(content: str, metadata: Dict[str, Any], **kwargs) -> Dict[str, Any]:
    """
    Saves structured findings or reports into the agent's long-term vector database memory.
    Chunks the input document using a semantic/paragraph text splitter with 15% overlap.
    """
    try:
        # Validate required metadata fields as specified by schema
        if "ticker" not in metadata or "source_type" not in metadata:
            return {
                "status": "error",
                "message": "Metadata must contain 'ticker' and 'source_type'."
            }

        collection = get_research_collection()

        # Flatten metadata to ensure primitive types for ChromaDB compatibility
        flat_metadata = {}
        for k, v in metadata.items():
            if isinstance(v, (str, int, float, bool)):
                flat_metadata[k] = v
            else:
                flat_metadata[k] = str(v)

        # Implement semantic/paragraph chunking (RecursiveCharacterTextSplitter)
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1500,
            chunk_overlap=225,  # strictly enforced 15% overlap
            separators=["\n\n", "\n", " ", ""]
        )
        chunks = splitter.split_text(content)
        if not chunks:
            chunks = [content]

        doc_ids = [f"doc_{uuid.uuid4().hex[:12]}" for _ in chunks]
        metadatas = [flat_metadata] * len(chunks)

        collection.add(
            documents=chunks,
            metadatas=metadatas,
            ids=doc_ids
        )
        return {
            "status": "success",
            "chunks_count": len(chunks),
            "message": f"Content successfully split into {len(chunks)} chunks and indexed in long-term memory."
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to store in vector database: {e}"
        }


def vector_db_search(query: str, top_k: int = 3, **kwargs) -> Dict[str, Any]:
    """
    Searches the agent's long-term memory (vector database) for previously retrieved research findings.
    Enforces a strict top_k limit (default 3) and a similarity distance threshold of 1.4.
    """
    try:
        collection = get_research_collection()
        # Enforce strict top_k = 3 for efficiency and focus
        limit = min(3, max(1, top_k))

        results = collection.query(
            query_texts=[query],
            n_results=limit
        )

        formatted_results = []
        if results and results.get("documents"):
            for i in range(len(results["documents"][0])):
                dist = results["distances"][0][i] if results.get("distances") else 0.0
                # Enforce similarity distance threshold (Chroma L2 distance <= 1.4)
                if results.get("distances") and dist > 1.4:
                    continue
                formatted_results.append({
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                    "distance": dist
                })

        return {
            "query": query,
            "results": formatted_results
        }
    except Exception as e:
        return {
            "error": f"Failed to query vector database: {e}"
        }


# Register tools with global ToolRegistry
tool_registry.register_tool("vector_db_store", vector_db_store)
tool_registry.register_tool("vector_db_search", vector_db_search)

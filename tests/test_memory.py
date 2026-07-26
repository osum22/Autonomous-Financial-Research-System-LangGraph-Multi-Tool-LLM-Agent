import os
import shutil
import pytest
from config.settings import settings

# Override ChromaDB path for testing to isolate tests from production database
TEST_DB_PATH = "./memory/test_chromadb"
settings.CHROMA_DB_PATH = TEST_DB_PATH

from memory.vector_db import get_chroma_client, get_research_collection, get_episodic_collection
from tools.vector_db import vector_db_store, vector_db_search
from memory.episodic import EpisodicMemoryTracker


@pytest.fixture(scope="module", autouse=True)
def clean_test_db():
    """Fixture to clean up the test database folder before and after test execution."""
    test_abs_path = os.path.abspath(TEST_DB_PATH)
    if os.path.exists(test_abs_path):
        try:
            shutil.rmtree(test_abs_path)
        except Exception:
            pass
    yield
    if os.path.exists(test_abs_path):
        try:
            shutil.rmtree(test_abs_path)
        except Exception:
            pass


def test_chroma_client_initialization():
    """Verify ChromaDB client initializes and collections can be created."""
    client = get_chroma_client()
    assert client is not None

    research_coll = get_research_collection()
    assert research_coll is not None
    assert research_coll.name == "financial_research_memory"

    episodic_coll = get_episodic_collection()
    assert episodic_coll is not None
    assert episodic_coll.name == "financial_episodic_memory"


def test_vector_db_store_and_search():
    """Verify that vector_db_store and vector_db_search execute correctly."""
    # 1. Store test report snippet
    content = "Autonomous Financial Research System reports that Microsoft (MSFT) has completed its Azure Quantum compute integration."
    metadata = {
        "ticker": "MSFT",
        "source_type": "report",
        "date": "2026-06-15"
    }

    store_res = vector_db_store(content=content, metadata=metadata)
    assert store_res["status"] == "success"
    assert "chunks_count" in store_res

    # 2. Search for the snippet semantically
    search_res = vector_db_search(query="Microsoft Azure Quantum compute", top_k=2)
    assert "results" in search_res
    results = search_res["results"]
    assert len(results) > 0

    # Ensure document text matches or is contained
    assert "Microsoft" in results[0]["content"]
    assert results[0]["metadata"]["ticker"] == "MSFT"
    assert results[0]["metadata"]["source_type"] == "report"


def test_episodic_memory_tracker():
    """Verify that episodic memory logs runs to JSON and indexes them in ChromaDB."""
    test_log_path = "./memory/test_episodic_log.json"
    if os.path.exists(test_log_path):
        os.remove(test_log_path)

    tracker = EpisodicMemoryTracker(log_path=test_log_path)

    query = "Analyze Apple Inc. Q2 earnings"
    plan = [{"step_id": "step_1", "tool_name": "financial_api", "arguments": {"ticker": "AAPL"}}]
    tool_calls = [{"tool_name": "financial_api", "arguments": {"ticker": "AAPL"}, "status": "success"}]
    errors = []
    success = True
    final_report = "Apple Q2 earnings beat estimates on robust iPhone demand."

    # 1. Log episode
    episode_id = tracker.log_episode(
        query=query,
        plan=plan,
        tool_calls=tool_calls,
        errors=errors,
        success=success,
        final_report=final_report
    )
    assert episode_id.startswith("epi_")

    # 2. Verify it exists in JSON
    assert os.path.exists(test_log_path)
    with open(test_log_path, "r", encoding="utf-8") as f:
        data = json_load = pytest.importorskip("json").load(f)
        assert len(data) == 1
        assert data[0]["episode_id"] == episode_id
        assert data[0]["query"] == query

    # 3. Retrieve semantically from vector DB
    similar = tracker.get_similar_episodes(query="Apple Q2 earnings analysis", limit=5)
    assert len(similar) > 0
    # Check that our logged episode is among the similar retrieved episodes
    assert any(item["metadata"]["episode_id"] == episode_id for item in similar)

    # Clean up test log file
    if os.path.exists(test_log_path):
        os.remove(test_log_path)

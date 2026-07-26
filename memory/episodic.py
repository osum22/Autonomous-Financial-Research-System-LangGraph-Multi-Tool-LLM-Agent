import os
import json
import datetime
import uuid
from typing import List, Dict, Any
from memory.vector_db import get_episodic_collection


class EpisodicMemoryTracker:
    """
    Tracks and logs cognitive episodes (agent runs) to both a local JSON strategy journal
    and a ChromaDB vector store for semantic retrieval of historical execution trajectories.
    """
    def __init__(self, log_path: str = "./memory/episodic_log.json"):
        self.log_path = os.path.abspath(log_path)
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def log_episode(
        self,
        query: str,
        plan: List[Dict[str, Any]],
        tool_calls: List[Dict[str, Any]],
        errors: List[Dict[str, Any]],
        success: bool,
        final_report: str
    ) -> str:
        """
        Logs a single agent research session to the episodic strategy journal.
        Indexes the trajectory in ChromaDB for future semantic lookup.
        """
        episode_id = f"epi_{int(datetime.datetime.now(datetime.UTC).timestamp())}_{uuid.uuid4().hex[:6]}"
        timestamp = datetime.datetime.now(datetime.UTC).isoformat()

        # 1. Structure the episode record
        episode_record = {
            "episode_id": episode_id,
            "timestamp": timestamp,
            "query": query,
            "plan": plan,
            "tool_calls": tool_calls,
            "errors": errors,
            "success": success,
            "report_length": len(final_report) if final_report else 0
        }

        # 2. Save to local JSON file
        episodes = []
        if os.path.exists(self.log_path):
            try:
                with open(self.log_path, "r", encoding="utf-8") as f:
                    episodes = json.load(f)
                    if not isinstance(episodes, list):
                        episodes = []
            except Exception as e:
                print(f"[Episodic Log Error] Failed to read JSON log: {e}")

        episodes.append(episode_record)
        try:
            with open(self.log_path, "w", encoding="utf-8") as f:
                json.dump(episodes, f, indent=2)
        except Exception as e:
            print(f"[Episodic Log Error] Failed to write JSON log: {e}")

        # 3. Index semantically in ChromaDB
        try:
            collection = get_episodic_collection()
            
            # Construct a clear summary document representing the execution trajectory
            steps_desc = []
            for i, tc in enumerate(tool_calls):
                steps_desc.append(f"Step {i+1}: Tool '{tc.get('tool_name')}' with arguments {tc.get('arguments')} (Status: {tc.get('status')})")
            
            errors_desc = []
            for err in errors:
                errors_desc.append(f"Error in step '{err.get('step_id')}' using '{err.get('tool_name')}': {err.get('error')}")

            document_content = (
                f"Research Query: {query}\n"
                f"Execution Success: {success}\n"
                f"Steps Executed:\n" + ("\n".join(steps_desc) if steps_desc else "None") + "\n"
                f"Errors Encountered:\n" + ("\n".join(errors_desc) if errors_desc else "None")
            )

            # Extract basic metadata
            # Try to guess a ticker from the query
            ticker = "N/A"
            for word in query.replace(".", "").replace(",", "").split():
                if word.isupper() and 1 < len(word) <= 5:
                    ticker = word
                    break

            metadata = {
                "ticker": ticker,
                "success": str(success),
                "timestamp": timestamp,
                "episode_id": episode_id
            }

            collection.add(
                documents=[document_content],
                metadatas=[metadata],
                ids=[episode_id]
            )
            print(f"[Episodic Memory] Successfully indexed episode {episode_id} in vector store.")
        except Exception as e:
            print(f"[Episodic Memory Warning] Failed to index trajectory in ChromaDB: {e}")

        return episode_id

    def get_similar_episodes(self, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Retrieves semantically similar historical agent executions from the vector store.
        """
        try:
            collection = get_episodic_collection()
            results = collection.query(
                query_texts=[query],
                n_results=limit
            )
            
            similar_episodes = []
            if results and results.get("documents"):
                for i in range(len(results["documents"][0])):
                    similar_episodes.append({
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                        "distance": results["distances"][0][i] if results.get("distances") else 0.0
                    })
            return similar_episodes
        except Exception as e:
            print(f"[Episodic Memory Warning] Failed to search historical episodes: {e}")
            return []

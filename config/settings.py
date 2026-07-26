import os
import warnings

# Suppress LangChain deprecation warnings related to Vertex AI since we rely on GCP auth
warnings.filterwarnings("ignore", category=DeprecationWarning, module="langchain.*")
warnings.filterwarnings("ignore", module="langchain.*")

from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Autonomous Financial Research System Settings — loads from .env file or environment variables.

    LLM Strategy:
        - Primary:  Google Vertex AI (gemini-1.5-flash) using a Service Account JSON.
        - Option:   Google Gemini 2.5 Flash via OpenAI-compatible endpoint (AI Studio).
        - Fallback: Standard OpenAI endpoint (gpt-4o-mini).

    Embedding Strategy:
        - Primary:  Google Vertex AI (text-embedding-004) using a Service Account JSON.
        - Option:   Google gemini-embedding-001 via langchain_google_genai (AI Studio).
        - Fallback: Local all-MiniLM-L6-v2 (sentence-transformers) — zero cost.
    """

    # --------------------------------------------------------------------------
    # 1. LLM Provider Toggle
    # --------------------------------------------------------------------------
    LLM_PROVIDER: str = Field(
        default="vertex",
        description="Active LLM backend. Options: 'vertex' | 'gemini' | 'openai'"
    )

    # --------------------------------------------------------------------------
    # 2. Google Vertex AI Config (Primary)
    #    Uses a Service Account JSON key for enterprise Google Cloud billing.
    # --------------------------------------------------------------------------
    GCP_PROJECT_ID: str = Field(default="ara-1-499519")
    GCP_LOCATION: str = Field(default="us-central1")
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = Field(default=None)
    VERTEX_MODEL: str = Field(default="gemini-2.5-flash")
    VERTEX_EMBEDDING_MODEL: str = Field(default="gemini-embedding-001")

    # --------------------------------------------------------------------------
    # 3. Google Gemini Config (Option — AI Studio API Key)
    # --------------------------------------------------------------------------
    GEMINI_API_KEY: Optional[str] = Field(default=None)
    GEMINI_BASE_URL: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta/openai/"
    )
    GEMINI_MODEL: str = Field(default="gemini-2.5-flash")

    # --------------------------------------------------------------------------
    # 4. OpenAI Config (Fallback — for final submission validation runs)
    # --------------------------------------------------------------------------
    OPENAI_API_KEY: Optional[str] = Field(default=None)
    OPENAI_BASE_URL: str = Field(default="https://api.openai.com/v1")
    OPENAI_MODEL: str = Field(default="gpt-4o-mini")

    # --------------------------------------------------------------------------
    # 5. Embedding Configuration
    #    Provider options:
    #      'vertex' → text-embedding-004 via langchain_google_vertexai
    #      'google' → gemini-embedding-001 via langchain_google_genai
    #      'local'  → all-MiniLM-L6-v2 via sentence-transformers (zero cost)
    # --------------------------------------------------------------------------
    EMBEDDING_PROVIDER: str = Field(
        default="vertex",
        description="Embedding backend. Options: 'vertex' | 'google' | 'local'"
    )
    GOOGLE_EMBEDDING_MODEL: str = Field(default="gemini-embedding-001")
    LOCAL_EMBEDDING_MODEL: str = Field(default="all-MiniLM-L6-v2")

    # --------------------------------------------------------------------------
    # 6. Search & Financial APIs
    # --------------------------------------------------------------------------
    TAVILY_API_KEY: Optional[str] = Field(default=None)
    ALPHA_VANTAGE_API_KEY: Optional[str] = Field(default=None)
    NEWS_API_KEY: Optional[str] = Field(default=None)
    FMP_API_KEY: Optional[str] = Field(default=None)

    # --------------------------------------------------------------------------
    # 7. Storage & Logging
    # --------------------------------------------------------------------------
    CHROMA_DB_PATH: str = Field(default="./memory/chromadb")
    LOG_LEVEL: str = Field(default="INFO")

    # Pydantic-settings: reads from .env in project root
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def __init__(self, **values):
        super().__init__(**values)
        # Automatically set GOOGLE_APPLICATION_CREDENTIALS in env so Google SDK picks it up
        if self.GOOGLE_APPLICATION_CREDENTIALS:
            path = self.GOOGLE_APPLICATION_CREDENTIALS
            if not os.path.isabs(path):
                project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                path = os.path.abspath(os.path.join(project_root, path))
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = path

    # --------------------------------------------------------------------------
    # Helper methods
    # --------------------------------------------------------------------------

    def get_llm_credentials(self) -> dict:
        """
        Returns kwargs for `langchain_openai.ChatOpenAI` based on the active provider.
        (Kept for compatibility with legacy specifications).
        """
        if self.LLM_PROVIDER.lower() == "gemini":
            return {
                "base_url": self.GEMINI_BASE_URL,
                "api_key": self.GEMINI_API_KEY or "",
                "model_name": self.GEMINI_MODEL,
            }
        else:  # openai
            return {
                "base_url": self.OPENAI_BASE_URL,
                "api_key": self.OPENAI_API_KEY or "",
                "model_name": self.OPENAI_MODEL,
            }

    def get_llm(self):
        """
        Returns an initialized LangChain Chat Model based on the active provider.
        """
        provider = self.LLM_PROVIDER.lower()
        if provider == "vertex":
            from langchain_google_vertexai import ChatVertexAI
            return ChatVertexAI(
                model=self.VERTEX_MODEL,
                project=self.GCP_PROJECT_ID,
                location=self.GCP_LOCATION,
            )
        elif provider == "gemini":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                base_url=self.GEMINI_BASE_URL,
                api_key=self.GEMINI_API_KEY or "",
                model_name=self.GEMINI_MODEL,
            )
        elif provider == "openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                base_url=self.OPENAI_BASE_URL,
                api_key=self.OPENAI_API_KEY or "",
                model_name=self.OPENAI_MODEL,
            )
        else:
            raise ValueError(f"Unsupported LLM provider: {self.LLM_PROVIDER}")

    def get_embeddings(self):
        """
        Returns an initialized LangChain Embeddings model based on the active provider.
        """
        provider = self.EMBEDDING_PROVIDER.lower()
        if provider == "vertex":
            from langchain_google_vertexai import VertexAIEmbeddings
            return VertexAIEmbeddings(
                model_name=self.VERTEX_EMBEDDING_MODEL,
                project=self.GCP_PROJECT_ID,
                location=self.GCP_LOCATION,
            )
        elif provider == "google":
            from langchain_google_genai import GoogleGenerativeAIEmbeddings
            return GoogleGenerativeAIEmbeddings(
                model_name=self.GOOGLE_EMBEDDING_MODEL,
                google_api_key=self.GEMINI_API_KEY,
            )
        elif provider == "local":
            from langchain_community.embeddings import HuggingFaceEmbeddings
            return HuggingFaceEmbeddings(
                model_name=self.LOCAL_EMBEDDING_MODEL
            )
        else:
            raise ValueError(f"Unsupported Embedding provider: {self.EMBEDDING_PROVIDER}")

    def get_embedding_model_name(self) -> str:
        """Returns the active embedding model name based on EMBEDDING_PROVIDER."""
        if self.EMBEDDING_PROVIDER.lower() == "vertex":
            return self.VERTEX_EMBEDDING_MODEL
        elif self.EMBEDDING_PROVIDER.lower() == "google":
            return self.GOOGLE_EMBEDDING_MODEL
        return self.LOCAL_EMBEDDING_MODEL

    def is_google_embedding(self) -> bool:
        """True when using a Google-managed embedding API (requires key/credentials)."""
        return self.EMBEDDING_PROVIDER.lower() in ("google", "vertex")


# Single shared settings instance — import this everywhere in the project
settings = Settings()

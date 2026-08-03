"""Document loading, chunking, embeddings, and retrieval (Healthcare RAG)."""

from __future__ import annotations

import hashlib
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

# Quiet Chroma telemetry noise in student demos
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import chromadb
from chromadb.api.models.Collection import Collection
from openai import APIStatusError, AzureOpenAI

from app.config import Settings

logger = logging.getLogger("mediguide.rag")

CATEGORY_LABELS = {
    "clinical_guidelines": "Clinical Guidelines",
    "insurance_policies": "Insurance Policies",
    "patient_education": "Patient Education",
}

COLLECTION_NAME = "healthcare_knowledge_azure"


@dataclass
class RetrievedChunk:
    title: str
    category: str
    text: str
    score: float
    source_path: str


class AzureEmbeddingFunction:
    """Embedding helper using Azure OpenAI text-embedding deployments."""

    def __init__(self, client: AzureOpenAI, deployment: str, dimensions: int):
        self._client = client
        self._deployment = deployment
        self._dimensions = dimensions

    def _create_with_retry(self, texts: list[str] | str, *, attempts: int = 4):
        last_exc: Exception | None = None
        for i in range(attempts):
            try:
                return self._client.embeddings.create(
                    model=self._deployment,
                    input=texts,
                    dimensions=self._dimensions,
                )
            except APIStatusError as exc:
                last_exc = exc
                code = ""
                try:
                    code = str((exc.response.json() or {}).get("error", {}).get("code", ""))
                except Exception:
                    code = ""
                transient = exc.status_code in {404, 429, 500, 502, 503, 504} or code in {
                    "DeploymentNotFound",
                    "TooManyRequests",
                }
                if not transient or i == attempts - 1:
                    raise
                wait = 1.5 * (i + 1)
                logger.warning(
                    "Embedding call failed (%s). Retrying in %.1fs [%s/%s]...",
                    code or exc.status_code,
                    wait,
                    i + 1,
                    attempts,
                )
                time.sleep(wait)
            except Exception as exc:
                last_exc = exc
                if i == attempts - 1:
                    raise
                wait = 1.5 * (i + 1)
                logger.warning(
                    "Embedding connection issue (%s). Retrying in %.1fs...",
                    type(exc).__name__,
                    wait,
                )
                time.sleep(wait)
        if last_exc:
            raise last_exc
        raise RuntimeError("Embedding failed with no exception detail.")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._create_with_retry(texts)
        sorted_data = sorted(response.data, key=lambda item: item.index)
        return [list(item.embedding) for item in sorted_data]

    def embed_query(self, text: str) -> list[float]:
        response = self._create_with_retry(text)
        return list(response.data[0].embedding)


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            split_at = text.rfind("\n\n", start, end)
            if split_at <= start:
                split_at = text.rfind(". ", start, end)
            if split_at > start:
                end = split_at + 1
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


class KnowledgeBase:
    def __init__(self, settings: Settings):
        if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
            raise ValueError("Azure OpenAI endpoint and API key are required for embeddings.")

        self.settings = settings
        self.data_dir = Path(settings.data_dir)
        self.client = AzureOpenAI(
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            azure_endpoint=settings.azure_openai_endpoint.rstrip("/"),
        )
        self.embedder = AzureEmbeddingFunction(
            self.client,
            settings.azure_openai_embedding_deployment,
            settings.azure_openai_embedding_dimensions,
        )
        self.chroma = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self.collection: Collection = self.chroma.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": settings.azure_openai_embedding_deployment,
            },
        )
        self._lock = threading.Lock()
        self.index_status = "idle"
        self.index_error: str | None = None
        self.is_ready = self.collection.count() > 0

    def category_counts(self) -> dict[str, int]:
        counts = {label: 0 for label in CATEGORY_LABELS.values()}
        if self.collection.count() == 0:
            return counts
        raw = self.collection.get(include=["metadatas"])
        titles: dict[str, set[str]] = {label: set() for label in counts}
        for meta in raw.get("metadatas") or []:
            label = meta.get("category_label", "Unknown")
            titles.setdefault(label, set()).add(meta.get("title", ""))
        return {k: len(v) for k, v in titles.items()}

    def documents_indexed(self) -> int:
        return sum(self.category_counts().values())

    def _corpus_fingerprint(self, files: list[Path]) -> str:
        fingerprint = hashlib.sha256()
        fingerprint.update(self.settings.azure_openai_embedding_deployment.encode())
        fingerprint.update(str(self.settings.azure_openai_embedding_dimensions).encode())
        for path in files:
            fingerprint.update(path.read_bytes())
            fingerprint.update(str(path).encode())
        return fingerprint.hexdigest()

    def _existing_fingerprint(self) -> str | None:
        if self.collection.count() == 0:
            return None
        existing = self.collection.get(include=["metadatas"], limit=1)
        if existing.get("metadatas"):
            return existing["metadatas"][0].get("corpus_fingerprint")
        return None

    def index(self, force: bool = False) -> tuple[int, int]:
        with self._lock:
            return self._index_locked(force=force)

    def _index_locked(self, force: bool = False) -> tuple[int, int]:
        self.index_status = "indexing"
        self.index_error = None
        self.is_ready = False
        try:
            files = sorted(self.data_dir.rglob("*.md"))
            if not files:
                raise FileNotFoundError(f"No markdown knowledge files found in {self.data_dir}")

            digest = self._corpus_fingerprint(files)
            current = self._existing_fingerprint()
            if not force and current == digest and self.collection.count() > 0:
                logger.info(
                    "Knowledge base already indexed (%s chunks). Skipping.",
                    self.collection.count(),
                )
                self.index_status = "ready"
                self.is_ready = True
                return self.documents_indexed(), self.collection.count()

            logger.info("Indexing %s knowledge files with Azure embeddings...", len(files))
            try:
                self.chroma.delete_collection(COLLECTION_NAME)
            except Exception:
                pass
            self.collection = self.chroma.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={
                    "hnsw:space": "cosine",
                    "embedding_model": self.settings.azure_openai_embedding_deployment,
                },
            )

            ids: list[str] = []
            documents: list[str] = []
            metadatas: list[dict] = []

            for path in files:
                rel = path.relative_to(self.data_dir)
                category_key = rel.parts[0] if rel.parts else "unknown"
                category_label = CATEGORY_LABELS.get(category_key, category_key)
                text = path.read_text(encoding="utf-8")
                title = path.stem.replace("_", " ").title()
                first_line = text.splitlines()[0].lstrip("# ").strip() if text else title
                if first_line:
                    title = first_line

                for idx, chunk in enumerate(
                    chunk_text(text, self.settings.chunk_size, self.settings.chunk_overlap)
                ):
                    chunk_id = hashlib.md5(f"{path}:{idx}:{chunk[:40]}".encode()).hexdigest()
                    ids.append(chunk_id)
                    documents.append(chunk)
                    metadatas.append(
                        {
                            "title": title,
                            "category": category_key,
                            "category_label": category_label,
                            "source_path": str(rel),
                            "chunk_index": idx,
                            "corpus_fingerprint": digest,
                        }
                    )

            batch_size = 8  # smaller batches = steadier memory on Render free tier
            total = len(documents)
            for i in range(0, total, batch_size):
                batch_docs = documents[i : i + batch_size]
                batch_ids = ids[i : i + batch_size]
                batch_meta = metadatas[i : i + batch_size]
                logger.info(
                    "Embedding chunks %s-%s of %s...", i + 1, i + len(batch_docs), total
                )
                embeddings = self.embedder.embed_documents(batch_docs)
                self.collection.add(
                    ids=batch_ids,
                    documents=batch_docs,
                    metadatas=batch_meta,
                    embeddings=embeddings,
                )
                # Free temporary embedding tensors between batches
                del embeddings
                try:
                    import gc

                    gc.collect()
                except Exception:
                    pass

            self.index_status = "ready"
            self.is_ready = True
            logger.info("Indexing complete: %s docs, %s chunks.", len(files), total)
            return len(files), total
        except Exception as exc:
            self.index_status = "error"
            self.index_error = str(exc)
            self.is_ready = self.collection.count() > 0
            logger.exception("Indexing failed: %s", exc)
            raise

    def start_background_index(self, force: bool = False) -> None:
        if self.index_status == "indexing":
            return

        def _runner() -> None:
            try:
                self.index(force=force)
            except Exception:
                pass

        thread = threading.Thread(target=_runner, name="mediguide-indexer", daemon=True)
        thread.start()

    def list_all(self) -> list[dict]:
        """Return one entry per unique source document (not per chunk)."""
        if not self.is_ready or self.collection.count() == 0:
            return []
        result = self.collection.get(include=["documents", "metadatas"])
        docs_list = result.get("documents") or []
        metas_list = result.get("metadatas") or []

        seen: dict[str, dict] = {}
        for doc, meta in zip(docs_list, metas_list):
            path = meta.get("source_path", "")
            if path not in seen:
                seen[path] = {
                    "title": meta.get("title", "Untitled"),
                    "category": meta.get("category", "unknown"),
                    "category_label": meta.get("category_label", "Unknown"),
                    "source_path": path,
                    "snippet": doc[:300],
                    "full_text": doc,
                    "chunk_count": 1,
                }
            else:
                seen[path]["chunk_count"] += 1
                if len(seen[path]["full_text"]) < 6000:
                    seen[path]["full_text"] += "\n\n" + doc

        return sorted(seen.values(), key=lambda x: (x["category"], x["title"]))

    def retrieve(self, query: str, mode: str, top_k: int | None = None) -> list[RetrievedChunk]:
        if not self.is_ready or self.collection.count() == 0:
            return []

        k = top_k or self.settings.top_k
        allowed_categories = {
            "clinical_staff": {"clinical_guidelines", "insurance_policies"},
            "patient_education": {"patient_education", "insurance_policies"},
            "insurance": {"insurance_policies"},
        }.get(mode, {"clinical_guidelines", "insurance_policies", "patient_education"})

        query_embedding = self.embedder.embed_query(query)
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=max(k * 3, 8),
            include=["documents", "metadatas", "distances"],
        )

        chunks: list[RetrievedChunk] = []
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        for doc, meta, dist in zip(docs, metas, distances):
            if meta.get("category") not in allowed_categories:
                continue
            score = float(1.0 - dist) if dist is not None else 0.0
            chunks.append(
                RetrievedChunk(
                    title=meta.get("title", "Untitled"),
                    category=meta.get("category_label", meta.get("category", "Unknown")),
                    text=doc,
                    score=round(score, 4),
                    source_path=meta.get("source_path", ""),
                )
            )
            if len(chunks) >= k:
                break
        return chunks
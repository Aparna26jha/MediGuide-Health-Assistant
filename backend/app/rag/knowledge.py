"""Document loading, chunking, embeddings, and retrieval (Healthcare RAG)."""

from __future__ import annotations

import hashlib
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

try:
    import tiktoken
except ImportError:  # pragma: no cover
    tiktoken = None

# Quiet Chroma telemetry noise in student demos
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import chromadb
from chromadb.api.models.Collection import Collection
from openai import APIStatusError, AzureOpenAI

from app.config import DebugSettings, Settings

logger = logging.getLogger("mediguide.rag")

CATEGORY_LABELS = {
    "clinical_guidelines": "Clinical Guidelines",
    "insurance_policies": "Insurance Policies",
    "patient_education": "Patient Education",
}

COLLECTION_NAME = "healthcare_knowledge_azure"
DEFAULT_MIN_SCORE = 0.15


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


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    if tiktoken is not None:
        try:
            enc = tiktoken.encoding_for_model(model)
            return len(enc.encode(text))
        except Exception:
            pass
    return len(text.split())


def _normalize_text(text: str) -> str:
    return " ".join(text.strip().split())


def chunk_text(text: str, chunk_size: int, overlap: int, model: str = "gpt-4o-mini") -> list[str]:
    normalized = re.sub(r"\n{3,}", "\n\n", text).strip()

    if tiktoken is not None:
        try:
            enc = tiktoken.encoding_for_model(model)
            token_ids = enc.encode(normalized)
            if len(token_ids) <= chunk_size:
                return [normalized]

            chunks: list[str] = []
            start = 0
            while start < len(token_ids):
                end = min(len(token_ids), start + chunk_size)
                chunk = enc.decode(token_ids[start:end]).strip()
                if end < len(token_ids):
                    split_at = chunk.rfind(". ")
                    if split_at > int(len(chunk) * 0.5):
                        chunk = chunk[: split_at + 1].strip()
                        end = start + len(enc.encode(chunk))
                chunks.append(chunk)
                if end >= len(token_ids):
                    break
                start = max(end - overlap, start + 1)
            return chunks
        except Exception:
            pass

    tokens = normalized.split()
    if len(tokens) <= chunk_size:
        return [normalized]

    chunks = []
    start = 0
    while start < len(tokens):
        end = min(len(tokens), start + chunk_size)
        chunk = " ".join(tokens[start:end]).strip()
        if end < len(tokens):
            split_at = chunk.rfind(". ")
            if split_at > int(len(chunk) * 0.5):
                chunk = chunk[: split_at + 1].strip()
                end = start + len(chunk.split())
        chunks.append(chunk)
        if end >= len(tokens):
            break
        start = max(end - overlap, start + 1)
    return chunks


class KnowledgeBase:
    def __init__(self, settings: Settings, debug: DebugSettings | None = None):
        if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
            raise ValueError("Azure OpenAI endpoint and API key are required for embeddings.")

        self.settings = settings
        self.debug = debug or DebugSettings()
        self.data_dir = Path(settings.data_dir)
        if not self.data_dir.is_dir():
            raise ValueError(f"Knowledge data directory does not exist: {self.data_dir}")

        settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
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

    @staticmethod
    def _normalize_query(query: str) -> str:
        return " ".join(query.strip().split())

    @staticmethod
    def _validate_metadata(meta: dict[str, Any]) -> dict[str, Any]:
        return {
            "title": str(meta.get("title", "Untitled"))[:256],
            "category": str(meta.get("category", "unknown")),
            "category_label": str(meta.get("category_label", meta.get("category", "Unknown"))),
            "source_path": str(meta.get("source_path", "")),
            "chunk_index": int(meta.get("chunk_index", 0)),
            "corpus_fingerprint": str(meta.get("corpus_fingerprint", "")),
        }

    def _resolve_source_path(self, source_path: str) -> Path | None:
        try:
            resolved = (self.data_dir / source_path).resolve()
            if resolved.is_relative_to(self.data_dir.resolve()):
                return resolved
        except Exception:
            pass
        return None

    @staticmethod
    def _clip_query(query: str, max_tokens: int, model: str) -> str:
        tokens = query.split()
        if len(tokens) <= max_tokens:
            return query
        if tiktoken is not None:
            try:
                enc = tiktoken.encoding_for_model(model)
                token_list = enc.encode(query)
                clipped = enc.decode(token_list[:max_tokens])
                return clipped
            except Exception:
                pass
        return " ".join(tokens[:max_tokens])

    @staticmethod
    def _lexical_similarity(query: str, source_text: str) -> float:
        if not query or not source_text:
            return 0.0
        return SequenceMatcher(None, query.lower(), source_text.lower()).ratio()

    @staticmethod
    def _re_rank(query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
        ranked = []
        for candidate in candidates:
            lexical_score = KnowledgeBase._lexical_similarity(query, candidate.text)
            combined_score = candidate.score * 0.7 + lexical_score * 0.3
            ranked.append(
                RetrievedChunk(
                    title=candidate.title,
                    category=candidate.category,
                    text=candidate.text,
                    score=round(combined_score, 4),
                    source_path=candidate.source_path,
                )
            )
        return sorted(ranked, key=lambda item: item.score, reverse=True)

    def verify_index_integrity(self) -> tuple[int, int]:
        if self.collection.count() == 0:
            return 0, 0
        result = self.collection.get(include=["metadatas"])
        total = 0
        invalid = 0
        for meta in result.get("metadatas") or []:
            if not meta or not meta.get("source_path"):
                invalid += 1
            total += 1
        return total, invalid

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

            if self.debug.max_indexed_files is not None:
                files = files[: self.debug.max_indexed_files]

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
                logger.warning("Failed to delete existing collection during reindex; continuing.")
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
                    chunk_text(
                        text,
                        self.settings.chunk_size,
                        self.settings.chunk_overlap,
                        self.settings.tokenizer_model,
                    )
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

            batch_size = self.settings.embedding_batch_size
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

        query = self._normalize_query(query)
        if not query:
            return []

        query = self._clip_query(
            query, self.settings.query_token_limit, self.settings.tokenizer_model
        )
        k = top_k or self.settings.top_k
        allowed_categories = {
            "clinical_staff": {"clinical_guidelines", "insurance_policies"},
            "patient_education": {"patient_education", "insurance_policies"},
            "insurance": {"insurance_policies"},
        }.get(mode, {"clinical_guidelines", "insurance_policies", "patient_education"})

        query_embedding = self.embedder.embed_query(query)
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=max(k * self.settings.candidate_multiplier, 10),
            include=["documents", "metadatas", "distances"],
        )

        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        candidates: list[RetrievedChunk] = []
        for doc, meta, dist in zip(docs, metas, distances):
            if dist is None:
                continue

            metadata = self._validate_metadata(meta or {})
            if metadata["category"] not in allowed_categories:
                continue

            score = float(1.0 - dist)
            if score < max(self.settings.min_similarity_threshold, DEFAULT_MIN_SCORE):
                continue

            if self._resolve_source_path(metadata["source_path"]) is None:
                logger.warning(
                    "Skipping retrieval result with invalid source_path=%s",
                    metadata["source_path"],
                )
                continue

            candidates.append(
                RetrievedChunk(
                    title=metadata["title"],
                    category=metadata["category_label"],
                    text=doc,
                    score=round(score, 4),
                    source_path=metadata["source_path"],
                )
            )

        if self.settings.enable_re_ranking:
            candidates = self._re_rank(query, candidates)

        chunks: list[RetrievedChunk] = []
        seen_source_paths: set[str] = set()
        for candidate in candidates:
            if candidate.source_path in seen_source_paths:
                continue
            seen_source_paths.add(candidate.source_path)
            chunks.append(candidate)
            if len(chunks) >= k:
                break
        return chunks
"""Evaluation helpers for RAG retrieval accuracy and sample generation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from pydantic import BaseModel, Field

CATEGORY_TO_MODE = {
    "clinical_guidelines": "clinical_staff",
    "patient_education": "patient_education",
    "insurance_policies": "insurance",
}

QUESTION_TEMPLATES = {
    "clinical_guidelines": [
        "What are the recommended clinical guidelines for {title}?",
        "Summarize the outpatient guidance for {title}.",
        "Which approved clinical guideline document covers {title}?",
        "How should a clinician approach {title} according to current guidelines?",
        "What evidence-based recommendations exist for {title}?",
    ],
    "patient_education": [
        "Explain {title} in simple terms for a patient.",
        "What should a patient know about {title}?",
        "How can someone manage {title} at home?",
        "Describe the key patient education points for {title}.",
        "What does the approved consumer guide say about {title}?",
    ],
    "insurance_policies": [
        "What does insurance typically cover for {title}?",
        "Are prior authorizations required for {title}?",
        "Explain insurance policy rules for {title}.",
        "Which coverage document applies to {title}?",
        "How do payers handle {title}?",
    ],
}

EXTRA_TEMPLATES = [
    "What best practice is described for {title}?",
    "In which approved document can I find guidance on {title}?",
    "Give an overview of {title} from the approved knowledge base.",
    "What local document should I consult for {title}?",
    "Which patient or clinician resource covers {title}?",
]


class RetrievalSample(BaseModel):
    question: str
    mode: str
    expected_documents: list[str] = Field(min_items=1)


def _extract_title(path: Path) -> str:
    text = path.read_text(encoding="utf-8").strip()
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.strip().startswith("#"):
            return line.strip().lstrip("#").strip()
        return line.strip()
    return path.stem.replace("_", " ").title()


def _generate_questions(title: str, category_key: str, count: int) -> list[str]:
    mode_templates = QUESTION_TEMPLATES.get(category_key, EXTRA_TEMPLATES)
    questions: list[str] = []
    for template in mode_templates:
        questions.append(template.format(title=title))
    for i, extra in enumerate(EXTRA_TEMPLATES):
        questions.append(f"{extra.format(title=title)} ({i + 1})")
    if len(questions) > count:
        return questions[:count]
    extra_phrases = [
        f"What are the common patient education points for {title}?",
        f"How should clinicians interpret guidance on {title}?",
        f"Why is {title} important in the approved healthcare guidance?",
        f"Which document has the most actionable advice for {title}?",
        f"What does the project guidance recommend for {title}?",
    ]
    while len(questions) < count:
        questions.append(extra_phrases[len(questions) % len(extra_phrases)].format(title=title))
    return questions[:count]


def generate_evaluation_samples(data_dir: Path, questions_per_doc: int = 20) -> list[RetrievalSample]:
    samples: list[RetrievalSample] = []
    data_dir = Path(data_dir)
    for path in sorted(data_dir.rglob("*.md")):
        rel = path.relative_to(data_dir)
        category_key = rel.parts[0] if rel.parts else "unknown"
        if category_key not in CATEGORY_TO_MODE:
            continue
        title = _extract_title(path)
        mode = CATEGORY_TO_MODE[category_key]
        questions = _generate_questions(title, category_key, questions_per_doc)
        samples.extend(
            RetrievalSample(
                question=question,
                mode=mode,
                expected_documents=[str(rel).replace("\\", "/")],
            )
            for question in questions
        )
    return samples


def save_samples(output_path: Path, samples: Iterable[RetrievalSample]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps([sample.model_dump() for sample in samples], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_samples(source_path: Path) -> list[RetrievalSample]:
    with source_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return [RetrievalSample.model_validate(item) for item in data]

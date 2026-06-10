"""Extract structured skills, education, and grade from job description text."""
from __future__ import annotations

import re

# ── Skills keyword lists ───────────────────────────────────────────────────────

AI_ML_SKILLS = [
    "machine learning", "deep learning", "neural network", "natural language processing",
    "nlp", "computer vision", "reinforcement learning", "generative ai", "large language model",
    "llm", "gpt", "bert", "transformer", "ai governance", "ai ethics", "ai policy",
    "responsible ai", "explainable ai", "xai",
]

DATA_SKILLS = [
    "python", "r programming", "sql", "data analysis", "data science", "data engineering",
    "data visualization", "statistics", "statistical modeling", "econometrics",
    "tableau", "power bi", "excel", "pandas", "numpy", "scikit-learn", "tensorflow",
    "pytorch", "keras", "spark", "hadoop", "databricks", "bigquery",
]

SOFT_SKILLS = [
    "project management", "stakeholder engagement", "policy analysis", "communication",
    "leadership", "coordination", "capacity building", "knowledge management",
    "monitoring and evaluation", "m&e", "results-based management",
]

TOOLS = [
    "github", "git", "docker", "kubernetes", "aws", "azure", "google cloud", "gcp",
    "jira", "confluence", "powerpoint", "word", "sharepoint",
]

ALL_SKILLS = AI_ML_SKILLS + DATA_SKILLS + SOFT_SKILLS + TOOLS

# ── Education keywords ─────────────────────────────────────────────────────────

EDUCATION_LEVELS = [
    "phd", "ph.d", "doctorate", "doctoral",
    "master", "master's", "msc", "m.sc", "ma ", "mba",
    "bachelor", "bachelor's", "bsc", "b.sc", "undergraduate",
    "advanced degree", "university degree", "graduate degree",
]

EDUCATION_FIELDS = [
    "computer science", "data science", "artificial intelligence", "machine learning",
    "statistics", "mathematics", "information technology", "information systems",
    "engineering", "economics", "public policy", "international relations",
    "social science", "business administration",
]

# ── UN grade pattern ──────────────────────────────────────────────────────────

_GRADE_RE = re.compile(
    r"\b(P-?\d|D-?\d|G-?\d|NO-?\d|SB-?\d|SC-?\d|ICS-?\d{1,2}|"
    r"Principal|Senior|Junior|Mid-?level|Entry.?level)\b",
    re.IGNORECASE,
)


def extract_skills(text: str) -> list[str]:
    text_lower = text.lower()
    found = []
    for skill in ALL_SKILLS:
        if skill.lower() in text_lower:
            found.append(skill)
    return sorted(set(found))


def extract_education(text: str) -> list[str]:
    text_lower = text.lower()
    found = []
    for level in EDUCATION_LEVELS:
        if level.lower() in text_lower:
            found.append(level.strip())
    for field in EDUCATION_FIELDS:
        if field.lower() in text_lower:
            found.append(field)
    return sorted(set(found))


def extract_grade(text: str) -> str:
    m = _GRADE_RE.search(text)
    return m.group(0) if m else ""


def enrich(job: dict) -> dict:
    """Add skills, education, and grade to a job dict in-place."""
    blob = " ".join(filter(None, [
        job.get("title", ""),
        job.get("description", ""),
        job.get("organization", ""),
    ]))
    job["skills"] = extract_skills(blob)
    job["education"] = extract_education(blob)
    if not job.get("grade"):
        job["grade"] = extract_grade(blob)
    return job

"""Resume vs role-description similarity: TF-IDF vectors and cosine similarity (scikit-learn).

Pure: no database, no Flask. How it works:
  1. The role texts of all active roles form the "job corpus". The vectoriser LEARNS from it
     which words are common (low weight) and which are distinctive (high weight): this is IDF.
  2. The resume is turned into a vector in the SAME vocabulary. Resume words that no role uses
     are ignored, which is what we want: only role-relevant words can create similarity.
  3. Similarity is the cosine of the angle between the resume vector and each role vector.
Both vectors have length 1, so the cosine equals their dot product, and that dot product is a sum
of per-word products. The biggest ones are returned as the "why" (top_terms).

Honest limits: scores are small and uncalibrated (a long resume vs a short description rarely
exceeds 40%), so they are good for RANKING roles, not for thresholds or tiers. Repeating a
keyword is dampened (sublinear TF) but not prevented.
"""
import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

TOP_TERMS = 5

# The default tokenizer would turn "C++" into "c" and drop it. These words survive instead.
_REPLACEMENTS = (
    (re.compile(r"(?<![A-Za-z0-9])c\+\+", re.I), "cpp"),
    (re.compile(r"(?<![A-Za-z0-9])c#", re.I), "csharp"),
    (re.compile(r"(?<![A-Za-z0-9])\.net\b", re.I), "dotnet"),
)
_DISPLAY = {"cpp": "C++", "csharp": "C#", "dotnet": ".NET"}


@dataclass(frozen=True)
class TextMatch:
    similarity: float  # percent 0-100, two decimals
    top_terms: tuple[str, ...]  # words/phrases that contributed most, strongest first


def _preprocess(text: str) -> str:
    for pattern, replacement in _REPLACEMENTS:
        text = pattern.sub(replacement, text)
    return text.lower()


def _display(term: str) -> str:
    return " ".join(_DISPLAY.get(word, word) for word in term.split())


def _new_vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(
        preprocessor=_preprocess,
        stop_words="english",
        ngram_range=(1, 2),  # "machine learning" is one signal, not two unrelated words
        sublinear_tf=True,  # 1 + ln(count): repeating a word 20 times does not count 20 times
        norm="l2",
        token_pattern=r"(?u)\b\w\w+\b",
    )


def rank_by_text(resume_text: str, role_texts: dict[int, str]) -> dict[int, TextMatch]:
    """Similarity of the resume to every role text. Never raises on empty or odd input."""
    empty = {role_id: TextMatch(0.0, ()) for role_id in role_texts}
    if not role_texts or not resume_text.strip():
        return empty
    role_ids = list(role_texts)
    vectorizer = _new_vectorizer()
    try:
        role_matrix = vectorizer.fit_transform([role_texts[role_id] for role_id in role_ids])
    except ValueError:  # "empty vocabulary": the role texts held nothing but stop words
        return empty

    resume_vector = vectorizer.transform([resume_text])
    similarities = cosine_similarity(role_matrix, resume_vector).ravel()
    vocabulary = vectorizer.get_feature_names_out()

    result = {}
    for index, role_id in enumerate(role_ids):
        shared = role_matrix[index].multiply(resume_vector).tocoo()  # per-word contributions
        strongest = sorted(zip(shared.data, shared.col), key=lambda pair: (-pair[0], vocabulary[pair[1]]))
        similarity = min(max(float(similarities[index]), 0.0), 1.0)
        result[role_id] = TextMatch(
            round(similarity * 100, 2),
            tuple(_display(str(vocabulary[col])) for _, col in strongest[:TOP_TERMS]),
        )
    return result
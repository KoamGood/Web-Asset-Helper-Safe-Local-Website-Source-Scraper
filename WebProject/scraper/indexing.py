import json
import re
from pathlib import Path
import os


INDEX_FILENAME = "search-index.json"


def add_document(
    index_folder: Path,
    source_url: str,
    title: str,
    category: str,
    file_path: Path,
    content: str,
) -> Path:
    index_folder.mkdir(parents=True, exist_ok=True)
    index_path = index_folder / INDEX_FILENAME
    documents = []
    if index_path.exists():
        try:
            loaded = json.loads(index_path.read_text(encoding="utf-8"))
            documents = loaded if isinstance(loaded, list) else []
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            documents = []

    documents = [
        item
        for item in documents
        if isinstance(item, dict) and item.get("url") != source_url
    ]
    documents.append(
        {
            "url": source_url,
            "title": title,
            "category": category,
            "path": str(file_path),
            "content": content[:100_000],
        }
    )
    temporary_path = index_path.with_suffix(index_path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(documents, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(temporary_path, index_path)
    return index_path


def search_documents(index_folder: Path, query: str, limit: int = 20) -> list[dict]:
    index_path = index_folder / INDEX_FILENAME
    if not index_path.exists():
        return []

    try:
        loaded = json.loads(index_path.read_text(encoding="utf-8"))
        documents = loaded if isinstance(loaded, list) else []
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return []
    terms = [term.lower() for term in re.findall(r"\w+", query) if len(term) > 1]
    if not terms:
        return []

    results = []
    for document in documents:
        searchable = " ".join(
            [
                str(document.get("title", "")),
                str(document.get("url", "")),
                str(document.get("category", "")),
                str(document.get("content", "")),
            ]
        ).lower()
        score = sum(searchable.count(term) for term in terms)
        if score:
            results.append((score, document))

    results.sort(key=lambda item: (-item[0], str(item[1].get("title", ""))))
    matches = []
    for _, document in results[:limit]:
        result = dict(document)
        content = str(document.get("content", ""))
        lower_content = content.lower()
        positions = [lower_content.find(term) for term in terms]
        positions = [position for position in positions if position >= 0]
        if positions:
            start = max(0, min(positions) - 80)
            end = min(len(content), start + 240)
            result["snippet"] = content[start:end].replace("\n", " ")
        else:
            result["snippet"] = content[:240].replace("\n", " ")
        matches.append(result)
    return matches

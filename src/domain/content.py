import hashlib
import json


def compute_content_hash(
    *,
    title: str,
    description: str,
    price: int,
    category: str,
    city: str,
) -> str:
    """Считает sha256 по каноническому JSON содержимого объявления."""
    canonical = json.dumps(
        {
            "title": title,
            "description": description,
            "price": price,
            "category": category,
            "city": city,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

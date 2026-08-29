"""Market analysis: aggregates, diffs, and a conservative popularity score."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from src.utils import none_to_zero

PRICE_BANDS: tuple[tuple[str, int | None, int | None], ...] = (
    ("0-3,000", 0, 3000),
    ("3,001-5,000", 3001, 5000),
    ("5,001-10,000", 5001, 10000),
    ("10,001-30,000", 10001, 30000),
    ("30,001-100,000", 30001, 100000),
    ("100,001+", 100001, None),
    ("unknown", None, None),
)


def popularity_score(row: dict[str, Any]) -> float:
    """score = reviews*3 + rating*10 + favorites*1 + sales*5. Missing values count as 0."""
    return (
        none_to_zero(row.get("review_count")) * 3
        + none_to_zero(row.get("rating")) * 10
        + none_to_zero(row.get("favorite_count")) * 1
        + none_to_zero(row.get("sales_count")) * 5
    )


def price_band(price: int | None) -> str:
    if price is None:
        return "unknown"
    for label, low, high in PRICE_BANDS:
        if low is None:
            continue
        if high is None and price >= low:
            return label
        if high is not None and low <= price <= high:
            return label
    return "unknown"


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def analyze(
    current_rows: list[dict[str, Any]],
    previous_by_url: dict[str, Any],
    *,
    fetched_at: str,
) -> dict[str, Any]:
    enriched: list[dict[str, Any]] = []
    new_products: list[dict[str, Any]] = []
    review_up: list[dict[str, Any]] = []
    price_changed: list[dict[str, Any]] = []
    rank_up: list[dict[str, Any]] = []
    ranking_changed: list[dict[str, Any]] = []

    category_counter: Counter[str] = Counter()
    keyword_counter: Counter[str] = Counter()
    band_counter: Counter[str] = Counter()
    keyword_scores: dict[str, float] = defaultdict(float)

    for row in current_rows:
        item = dict(row)
        url = item.get("product_url")
        previous = previous_by_url.get(url) if url else None
        item["score"] = popularity_score(item)
        item["price_band"] = price_band(_as_int(item.get("price")))
        item["is_new"] = previous is None
        item["review_delta"] = None
        item["price_delta"] = None
        item["search_rank_delta"] = None
        item["ranking_position_delta"] = None

        if previous is None:
            new_products.append(item)
        else:
            prev_reviews = _as_int(previous.get("review_count"))
            curr_reviews = _as_int(item.get("review_count"))
            if prev_reviews is not None and curr_reviews is not None and curr_reviews > prev_reviews:
                item["review_delta"] = curr_reviews - prev_reviews
                review_up.append(item)

            prev_price = _as_int(previous.get("price"))
            curr_price = _as_int(item.get("price"))
            if prev_price is not None and curr_price is not None and curr_price != prev_price:
                item["price_delta"] = curr_price - prev_price
                price_changed.append(item)

            prev_rank = _as_int(previous.get("search_rank"))
            curr_rank = _as_int(item.get("search_rank"))
            same_keyword = previous.get("keyword") == item.get("keyword")
            if (
                same_keyword
                and prev_rank is not None
                and curr_rank is not None
                and curr_rank < prev_rank
            ):
                item["search_rank_delta"] = prev_rank - curr_rank
                rank_up.append(item)

            prev_pos = _as_int(previous.get("ranking_position"))
            curr_pos = _as_int(item.get("ranking_position"))
            if prev_pos is not None and curr_pos is not None and curr_pos != prev_pos:
                item["ranking_position_delta"] = prev_pos - curr_pos
                ranking_changed.append(item)

        category_counter[item.get("category") or "unknown"] += 1
        keyword_counter[item.get("keyword") or "unknown"] += 1
        band_counter[item["price_band"]] += 1
        keyword_scores[item.get("keyword") or "unknown"] += item["score"]
        enriched.append(item)

    high_reviews = sorted(
        [row for row in enriched if _as_int(row.get("review_count"))],
        key=lambda row: _as_int(row.get("review_count")) or 0,
        reverse=True,
    )[:20]
    top_scored = sorted(enriched, key=lambda row: row["score"], reverse=True)[:10]
    notable_categories = category_counter.most_common(10)
    notable_keywords = sorted(
        keyword_scores.items(),
        key=lambda pair: pair[1],
        reverse=True,
    )[:10]

    return {
        "fetched_at": fetched_at,
        "fetched_count": len(enriched),
        "new_product_count": len(new_products),
        "items": enriched,
        "high_review_items": high_reviews,
        "review_increased": sorted(review_up, key=lambda r: r.get("review_delta") or 0, reverse=True),
        "price_changed": price_changed,
        "search_rank_improved": sorted(
            rank_up, key=lambda r: r.get("search_rank_delta") or 0, reverse=True
        ),
        "ranking_changed": ranking_changed,
        "new_products": new_products,
        "top_scored": top_scored,
        "category_counts": notable_categories,
        "keyword_counts": keyword_counter.most_common(),
        "price_band_counts": [(label, band_counter.get(label, 0)) for label, *_ in PRICE_BANDS],
        "notable_keywords": notable_keywords,
        "previous_snapshot_count": len(previous_by_url),
    }

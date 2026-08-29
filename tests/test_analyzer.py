from src.analyzer import analyze, popularity_score, price_band


def test_popularity_score_treats_missing_as_zero():
    assert popularity_score({}) == 0
    assert popularity_score({"review_count": 10, "rating": 5}) == 10 * 3 + 5 * 10
    assert popularity_score(
        {"review_count": 2, "rating": 4.5, "favorite_count": 7, "sales_count": 3}
    ) == 2 * 3 + 4.5 * 10 + 7 + 3 * 5


def test_price_band():
    assert price_band(None) == "unknown"
    assert price_band(3000) == "0-3,000"
    assert price_band(5000) == "3,001-5,000"
    assert price_band(150000) == "100,001+"


def _row(**kwargs):
    base = {
        "product_url": "https://coconala.com/services/1",
        "title": "sample",
        "keyword": "WordPress",
        "price": 5000,
        "rating": 4.8,
        "review_count": 10,
        "favorite_count": 1,
        "sales_count": 2,
        "search_rank": 5,
        "ranking_position": 8,
        "category": "Web制作・HP作成・EC構築",
    }
    base.update(kwargs)
    return base


def test_analyze_detects_new_review_price_and_rank_changes():
    current = [
        _row(review_count=15, price=4500, search_rank=2, ranking_position=4),
        _row(product_url="https://coconala.com/services/2", title="new item", keyword="SEO"),
    ]
    previous = {
        "https://coconala.com/services/1": {
            "review_count": 10,
            "price": 5000,
            "search_rank": 5,
            "ranking_position": 8,
            "keyword": "WordPress",
        }
    }
    result = analyze(current, previous, fetched_at="2026-08-29T00:00:00+00:00")
    assert result["fetched_count"] == 2
    assert result["new_product_count"] == 1
    assert result["new_products"][0]["title"] == "new item"
    assert result["review_increased"][0]["review_delta"] == 5
    assert result["price_changed"][0]["price_delta"] == -500
    assert result["search_rank_improved"][0]["search_rank_delta"] == 3
    assert result["ranking_changed"][0]["ranking_position_delta"] == 4
    assert result["top_scored"]
    assert result["category_counts"][0][0] == "Web制作・HP作成・EC構築"

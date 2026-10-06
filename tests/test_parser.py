from pathlib import Path

from config import DEFAULT_KEYWORDS
from src.crawler import build_search_url
from src.parser import ParsedItem, parse_product_page, parse_search_results
from src.utils import parse_int

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def test_parse_search_listing_extracts_public_fields():
    html = (FIXTURES / "search_listing.html").read_text(encoding="utf-8")
    items = parse_search_results(
        html, page_url="https://coconala.com/search?keyword=WordPress", keyword="WordPress", page_number=1
    )
    assert len(items) == 3
    first = items[0]
    assert first.product_url.endswith("/services/1001")
    assert "WordPress" in (first.title or "")
    assert first.price == 5000
    assert first.rating == 4.9
    assert first.review_count == 128
    assert first.seller_name == "sample_seller_a"
    assert first.search_rank == 1
    assert first.page_number == 1
    assert first.keyword == "WordPress"


def test_parse_search_allows_missing_rating():
    html = (FIXTURES / "search_listing.html").read_text(encoding="utf-8")
    items = parse_search_results(html, page_url="fixture", keyword="資料作成", page_number=2)
    third = items[2]
    assert third.product_url.endswith("/services/1003")
    assert third.price == 3000
    assert third.rating is None
    assert third.review_count is None
    assert third.page_number == 2
    assert third.search_rank == 6


def test_parse_product_jsonld_and_ignore_individual_reviews():
    html = (FIXTURES / "product_1001.html").read_text(encoding="utf-8")
    item = parse_product_page(html, page_url="https://coconala.com/services/1001")
    assert item is not None
    assert item.price == 5000
    assert item.rating == 4.9
    assert item.review_count == 128
    assert item.favorite_count == 42
    assert item.sales_count == 130
    assert item.category == "Web制作・HP作成・EC構築"
    assert item.sub_category == "WordPress設定"
    assert item.seller_url.endswith("/users/9001")
    assert "公開前" in (item.title or "")
    dumped = item.__dict__
    assert "should_not_be_stored" not in str(dumped)
    assert "this personal review must not be saved" not in str(dumped)


def test_parse_int_rejects_concatenated_huge_numbers():
    blob = "1位 " + ("12345 " * 80) + " 999位"
    assert parse_int(blob) is not None
    assert parse_int(blob) <= 10**12
    huge = "9" * 40
    assert parse_int(huge) is None
    assert parse_int(2**63) is None


def test_parse_broken_html_returns_empty_not_raise():
    items = parse_search_results("<html><body>no cards</body></html>", page_url="x", keyword="SEO", page_number=1)
    assert items == []
    product = parse_product_page("<html></html>", page_url="https://coconala.com/services/1")
    assert isinstance(product, ParsedItem)


def test_default_keyword_is_wordpress_only():
    assert DEFAULT_KEYWORDS == ("wordpress",)
    assert build_search_url("wordpress", 1) == "https://coconala.com/search?keyword=wordpress"

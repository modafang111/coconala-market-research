"""HTML parsers. CSS selectors live in SELECTORS so markup changes are one-file edits.

Missing fields become None. Parser errors never abort the whole run.
Sample HTML under fixtures/ is the contract for tests.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Iterable

from bs4 import BeautifulSoup, Tag

from src.utils import clip_text, normalize_url, parse_float, parse_int, parse_price_jpy

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Edit this mapping when Coconala markup changes.
# Each key has one or more CSS selectors tried in order.
# ---------------------------------------------------------------------------
SELECTORS: dict[str, list[str]] = {
    "search_item": [
        ".c-serviceListItem",
        ".c-searchPageItemList",
        "article.service-card",
        "[data-service-id]",
    ],
    "search_link": [
        "a.c-serviceListItem_link",
        "a[href*='/services/']",
    ],
    "search_title": [
        ".c-serviceListItemColContentHeader_overview",
        ".c-serviceListItemColContentHeader_title",
        "h2",
        "h3",
    ],
    "search_catchphrase": [
        ".c-serviceListItemColContentHeader_catchphrase",
    ],
    "search_description": [
        ".c-serviceListItemColContentHeader_description",
    ],
    "search_seller_name": [
        ".c-serviceListItemColContentFooterInfoUser_name",
        ".c-userName",
    ],
    "search_seller_link": [
        "a[href*='/users/']",
    ],
    "search_rating": [
        ".c-serviceListItemColContentFooterPriceRating_score",
        ".c-ratingStars",
    ],
    "search_review_count": [
        ".c-serviceListItemColContentFooterPriceRating_count",
    ],
    "search_price": [
        ".c-serviceListItemColContentFooterPrice_price",
        ".c-serviceListItemColContentFooter_price",
    ],
    "search_image": [
        "img.c-staticImage_thumbnailImage",
        ".c-serviceListItemColImage img",
        "img[alt]",
    ],
    "search_favorite": [
        ".c-favButtonTextCountSp_num",
        "[class*='favorite']",
    ],
    "search_sales": [
        ".c-performance_sales .c-performance_content",
        "[class*='sales']",
    ],
    "search_ranking": [
        ".c-rank",
        "[class*='ranking']",
    ],
    "product_title": [
        "h1.c-overview_overview",
        "h1",
        "meta[property='og:title']",
    ],
    "product_description": [
        ".c-overview_text",
        "meta[property='og:description']",
    ],
    "product_price": [
        ".c-price_price",
        ".c-price",
    ],
    "product_image": [
        "meta[property='og:image']",
        "img.c-staticImage_thumbnailImage",
    ],
    "product_seller_name": [
        ".c-profile_name",
        "a[href*='/users/']",
    ],
    "product_seller_link": [
        "a[href*='/users/']",
    ],
    "product_favorite": [
        ".c-favButtonTextCountSp_num",
        ".c-serviceContentsMenuPc_fav",
    ],
    "product_sales": [
        ".c-performance_sales .c-performance_content",
        ".c-performance_item.c-performance_sales",
    ],
    "product_rating": [
        ".c-performance_rating .c-performance_content",
        ".c-ratingStars",
    ],
    "breadcrumb_jsonld": [
        "script[data-hid='json-ld-breadcrumb']",
        "script[type='application/ld+json']",
    ],
    "product_jsonld": [
        "script[data-hid='json-ld-product']",
        "script[type='application/ld+json']",
    ],
}


@dataclass
class ParsedItem:
    product_url: str
    title: str | None = None
    seller_name: str | None = None
    seller_url: str | None = None
    category: str | None = None
    sub_category: str | None = None
    price: int | None = None
    rating: float | None = None
    review_count: int | None = None
    favorite_count: int | None = None
    sales_count: int | None = None
    ranking_position: int | None = None
    description_excerpt: str | None = None
    image_url: str | None = None
    keyword: str | None = None
    search_rank: int | None = None
    page_number: int | None = None
    parse_warnings: list[str] = field(default_factory=list)

    def merge_from(self, other: "ParsedItem") -> None:
        for name in (
            "title",
            "seller_name",
            "seller_url",
            "category",
            "sub_category",
            "price",
            "rating",
            "review_count",
            "favorite_count",
            "sales_count",
            "ranking_position",
            "description_excerpt",
            "image_url",
        ):
            current = getattr(self, name)
            incoming = getattr(other, name)
            if incoming is not None and incoming != "":
                setattr(self, name, incoming)
        self.parse_warnings.extend(other.parse_warnings)


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _first_el(root: Tag, keys: Iterable[str]) -> Tag | None:
    for key in keys:
        for selector in SELECTORS.get(key, [key]):
            try:
                found = root.select_one(selector)
            except Exception:  # noqa: BLE001
                continue
            if found is not None:
                return found
    return None


def _text(root: Tag | None) -> str | None:
    if root is None:
        return None
    if root.name == "meta":
        content = root.get("content")
        return str(content).strip() if content else None
    text = root.get_text(" ", strip=True)
    return text or None


def _attr(root: Tag | None, name: str) -> str | None:
    if root is None:
        return None
    value = root.get(name)
    if isinstance(value, list):
        value = value[0] if value else None
    if not value:
        return None
    return str(value).strip()


def _safe_json_loads(raw: str) -> Any | None:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _iter_jsonld(soup: BeautifulSoup) -> list[dict[str, Any]]:
    blobs: list[dict[str, Any]] = []
    for script in soup.select("script[type='application/ld+json']"):
        raw = script.string or script.get_text() or ""
        data = _safe_json_loads(raw.strip())
        if data is None:
            continue
        if isinstance(data, list):
            blobs.extend(item for item in data if isinstance(item, dict))
        elif isinstance(data, dict):
            blobs.append(data)
            graph = data.get("@graph")
            if isinstance(graph, list):
                blobs.extend(item for item in graph if isinstance(item, dict))
    return blobs


def _type_of(node: dict[str, Any]) -> str:
    value = node.get("@type")
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    return str(value or "")


def _extract_categories_from_breadcrumb(node: dict[str, Any]) -> tuple[str | None, str | None]:
    elements = node.get("itemListElement") or []
    names: list[str] = []
    if not isinstance(elements, list):
        return None, None
    for element in elements:
        if not isinstance(element, dict):
            continue
        item = element.get("item") or {}
        name = None
        if isinstance(item, dict):
            name = item.get("name")
        if not name:
            name = element.get("name")
        if name and str(name) not in {"ココナラTOP", "TOP", "ココナラ"}:
            names.append(str(name))
    if not names:
        return None, None
    category = names[0]
    sub_category = names[1] if len(names) > 1 else None
    return category, sub_category


def _parse_favorite(text: str | None) -> int | None:
    if not text:
        return None
    match = re.search(r"お気に入り\s*[\(（]?\s*([\d,]+)", text)
    if match:
        return parse_int(match.group(1))
    if len(text) > 40:
        return None
    return parse_int(text)


def _parse_ranking(text: str | None) -> int | None:
    if not text:
        return None
    match = re.search(r"(\d{1,6})\s*位", text)
    if match:
        return parse_int(match.group(1))
    return None


def parse_search_results(
    html: str,
    *,
    page_url: str,
    keyword: str,
    page_number: int,
) -> list[ParsedItem]:
    items: list[ParsedItem] = []
    try:
        soup = _soup(html)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to parse search HTML for %s: %s", page_url, exc)
        return items

    cards: list[Tag] = []
    for selector in SELECTORS["search_item"]:
        try:
            cards = [el for el in soup.select(selector) if isinstance(el, Tag)]
        except Exception:  # noqa: BLE001
            cards = []
        if cards:
            break

    rank_base = (page_number - 1) * max(len(cards), 1)
    for offset, card in enumerate(cards, start=1):
        try:
            parsed = _parse_search_card(
                card,
                keyword=keyword,
                page_number=page_number,
                search_rank=rank_base + offset,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Skipping one search card: %s", exc)
            continue
        if parsed is not None:
            items.append(parsed)
    return items


def _parse_search_card(
    card: Tag,
    *,
    keyword: str,
    page_number: int,
    search_rank: int,
) -> ParsedItem | None:
    link = _first_el(card, ["search_link"])
    href = _attr(link, "href") or _attr(card.find("a"), "href")
    product_url = normalize_url(href)
    if not product_url or "/services/" not in product_url:
        return None

    title = clip_text(_text(_first_el(card, ["search_title"])), 200)
    catchphrase = clip_text(_text(_first_el(card, ["search_catchphrase"])), 200)
    if title and catchphrase and catchphrase not in title:
        title = f"{title} {catchphrase}"

    description = clip_text(_text(_first_el(card, ["search_description"])))
    seller_name = clip_text(_text(_first_el(card, ["search_seller_name"])), 80)
    seller_url = normalize_url(_attr(_first_el(card, ["search_seller_link"]), "href"))
    rating = parse_float(_text(_first_el(card, ["search_rating"])))
    review_count = parse_int(_text(_first_el(card, ["search_review_count"])))
    price = parse_price_jpy(_text(_first_el(card, ["search_price"])))
    image = _first_el(card, ["search_image"])
    image_url = normalize_url(_attr(image, "src") or _attr(image, "data-src"))
    favorite_count = _parse_favorite(_text(_first_el(card, ["search_favorite"])))
    sales_count = parse_int(_text(_first_el(card, ["search_sales"])))
    ranking_position = _parse_ranking(_text(_first_el(card, ["search_ranking"])))

    warnings: list[str] = []
    if not title:
        warnings.append("missing_title")
    if price is None:
        warnings.append("missing_price")

    return ParsedItem(
        product_url=product_url,
        title=title,
        seller_name=seller_name,
        seller_url=seller_url,
        price=price,
        rating=rating,
        review_count=review_count,
        favorite_count=favorite_count,
        sales_count=sales_count,
        ranking_position=ranking_position,
        description_excerpt=description,
        image_url=image_url,
        keyword=keyword,
        search_rank=search_rank,
        page_number=page_number,
        parse_warnings=warnings,
    )


def parse_product_page(html: str, *, page_url: str) -> ParsedItem | None:
    try:
        soup = _soup(html)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to parse product HTML for %s: %s", page_url, exc)
        return None

    item = ParsedItem(product_url=normalize_url(page_url) or page_url)
    _apply_jsonld(item, soup)
    _apply_product_css(item, soup)
    if not item.title and not item.price and not item.review_count:
        item.parse_warnings.append("product_fields_empty")
    return item


def _apply_jsonld(item: ParsedItem, soup: BeautifulSoup) -> None:
    for node in _iter_jsonld(soup):
        type_name = _type_of(node)
        if "BreadcrumbList" in type_name:
            category, sub_category = _extract_categories_from_breadcrumb(node)
            if category:
                item.category = category
            if sub_category:
                item.sub_category = sub_category
            continue
        if "Product" not in type_name:
            continue
        # Do not store individual reviews or reviewer names from JSON-LD.
        item.title = clip_text(str(node.get("name") or item.title or ""), 200) or item.title
        item.description_excerpt = clip_text(str(node.get("description") or ""), 240) or item.description_excerpt
        image = node.get("image")
        if isinstance(image, list) and image:
            image = image[0]
        if isinstance(image, str):
            item.image_url = normalize_url(image) or item.image_url
        category_text = node.get("category")
        if isinstance(category_text, str) and category_text.strip():
            parts = [p.strip() for p in re.split(r"[>／/]", category_text) if p.strip()]
            if parts:
                item.category = item.category or parts[0]
                if len(parts) > 1:
                    item.sub_category = item.sub_category or parts[1]
        offers = node.get("offers") or {}
        if isinstance(offers, list) and offers:
            offers = offers[0]
        if isinstance(offers, dict):
            item.price = parse_int(offers.get("price")) or item.price
            seller = offers.get("seller") or {}
            if isinstance(seller, dict):
                item.seller_name = clip_text(str(seller.get("name") or ""), 80) or item.seller_name
                item.seller_url = normalize_url(str(seller.get("url") or "")) or item.seller_url
        rating = node.get("aggregateRating") or {}
        if isinstance(rating, dict):
            item.rating = parse_float(rating.get("ratingValue")) or item.rating
            item.review_count = parse_int(rating.get("reviewCount")) or item.review_count


def _apply_product_css(item: ParsedItem, soup: BeautifulSoup) -> None:
    if not item.title:
        title = _text(_first_el(soup, ["product_title"]))
        if title:
            item.title = clip_text(title.replace(" | ココナラ", ""), 200)
    if not item.description_excerpt:
        description = _text(_first_el(soup, ["product_description"]))
        if description:
            item.description_excerpt = clip_text(description)
    if item.price is None:
        price = parse_price_jpy(_text(_first_el(soup, ["product_price"])))
        if price is not None:
            item.price = price
    if not item.image_url:
        image = _first_el(soup, ["product_image"])
        image_url = normalize_url(_attr(image, "content") or _attr(image, "src"))
        if image_url:
            item.image_url = image_url
    if not item.seller_name:
        item.seller_name = clip_text(_text(_first_el(soup, ["product_seller_name"])), 80)
    if not item.seller_url:
        item.seller_url = normalize_url(_attr(_first_el(soup, ["product_seller_link"]), "href"))
    favorite = _parse_favorite(_text(_first_el(soup, ["product_favorite"])))
    if favorite is not None:
        item.favorite_count = favorite
    sales = parse_int(_text(_first_el(soup, ["product_sales"])))
    if sales is not None:
        item.sales_count = sales
    if item.rating is None:
        rating = parse_float(_text(_first_el(soup, ["product_rating"])))
        if rating is not None:
            item.rating = rating
    if item.ranking_position is None:
        rank_label = soup.find(string=re.compile(r"ランキング"))
        ranking = _parse_ranking(soup.get_text(" ", strip=True)[:2000])
        if rank_label and ranking is not None:
            item.ranking_position = ranking


def has_captcha_or_block(html: str) -> str | None:
    lowered = html.lower()
    if "captcha" in lowered or "recaptcha" in lowered:
        return "captcha_or_challenge_detected"
    if "access denied" in lowered or "request blocked" in lowered:
        return "access_denied_or_blocked"
    return None

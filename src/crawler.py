"""Conservative public-page fetcher. requests first; Playwright is opt-in only."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from urllib.parse import urlencode

import requests

from config import BASE_URL, Settings
from src.compliance import ComplianceGuard, FetchDecision
from src.parser import ParsedItem, has_captcha_or_block, parse_product_page, parse_search_results
from src.utils import now_stamp

logger = logging.getLogger(__name__)

CONSECUTIVE_FAILURE_LIMIT = 3


class RateLimiter:
    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = interval_seconds
        self._last_monotonic = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        remaining = self._last_monotonic + self.interval_seconds - now
        if remaining > 0:
            time.sleep(remaining)
        self._last_monotonic = time.monotonic()


@dataclass
class CrawlResult:
    items: list[ParsedItem] = field(default_factory=list)
    skips: list[tuple[str, str]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    used_live_http: bool = False
    source: str = "sample"


class Crawler:
    def __init__(self, settings: Settings, compliance: ComplianceGuard) -> None:
        self.settings = settings
        self.compliance = compliance
        self.limiter = RateLimiter(settings.request_interval_seconds)
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": settings.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ja,en;q=0.8",
            }
        )
        self._consecutive_failures = 0

    def close(self) -> None:
        self.session.close()

    def fetch_text(self, url: str, *, respect_robots: bool = True) -> tuple[int, str]:
        if respect_robots:
            decision = self.compliance.decide(url)
            if not decision.allowed:
                raise PermissionError(decision.reason)
        self.limiter.wait()
        if self.settings.html_backend == "playwright":
            return self._fetch_playwright(url)
        response = self.session.get(url, timeout=self.settings.request_timeout_seconds)
        return response.status_code, response.text or ""

    def _fetch_playwright(self, url: str) -> tuple[int, str]:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "HTML_BACKEND=playwright ですが playwright が未インストールです。"
                " pip install playwright && playwright install chromium"
            ) from exc
        timeout_ms = self.settings.request_timeout_seconds * 1000
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(user_agent=self.settings.user_agent)
                response = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                html = page.content()
                status = response.status if response is not None else 0
                return status, html
            finally:
                browser.close()

    def _record_skip(self, result: CrawlResult, url: str, reason: str) -> None:
        logger.warning("Skip %s (%s)", url, reason)
        result.skips.append((url, reason))

    def _maybe_save_raw(self, url: str, html: str, label: str) -> None:
        if not self.settings.save_raw_html:
            return
        safe = "".join(ch if ch.isalnum() else "_" for ch in label)[:80]
        path = self.settings.data_raw_dir / f"{now_stamp()}_{safe}.html"
        try:
            path.write_text(html, encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not save raw HTML: %s", exc)

    def collect(self) -> CrawlResult:
        if not self.settings.allow_live_fetch or self.settings.run_mode == "sample":
            logger.info("Using bundled sample HTML (live fetch disabled).")
            return self.collect_from_fixtures()
        return self.collect_live()

    def collect_from_fixtures(self) -> CrawlResult:
        result = CrawlResult(source="sample", used_live_http=False)
        listing = self.settings.fixtures_dir / "search_listing.html"
        if not listing.exists():
            result.errors.append(f"sample fixture missing: {listing}")
            return result
        html = listing.read_text(encoding="utf-8")
        items = parse_search_results(
            html,
            page_url=str(listing),
            keyword="WordPress",
            page_number=1,
        )
        by_url: dict[str, ParsedItem] = {}
        for item in items:
            detail = self._fixture_detail_for(item.product_url)
            if detail is not None:
                item.merge_from(detail)
            by_url[item.product_url] = item
        result.items = list(by_url.values())[: self.settings.max_items_per_run]
        if not result.items:
            result.skips.append((str(listing), "sample_parse_empty"))
        logger.info("Sample parse produced %s items", len(result.items))
        return result

    def _fixture_detail_for(self, product_url: str) -> ParsedItem | None:
        service_id = product_url.rstrip("/").split("/")[-1]
        path = self.settings.fixtures_dir / f"product_{service_id}.html"
        if not path.exists():
            return None
        html = path.read_text(encoding="utf-8")
        return parse_product_page(html, page_url=product_url)

    def collect_live(self) -> CrawlResult:
        result = CrawlResult(source="live", used_live_http=True)
        if not self.compliance.ensure_robots(self._robots_fetch):
            reason = self.compliance.last_robots_error() or "robots_txt_unavailable"
            result.errors.append(reason)
            self._record_skip(result, "https://coconala.com/robots.txt", reason)
            logger.error("Aborting live fetch: %s", reason)
            return result

        keywords = self.settings.keywords or ["WordPress"]
        per_keyword = max(1, self.settings.max_items_per_run // max(1, len(keywords)))
        collected: dict[str, ParsedItem] = {}

        for keyword in keywords:
            if len(collected) >= self.settings.max_items_per_run:
                break
            if self._consecutive_failures >= CONSECUTIVE_FAILURE_LIMIT:
                result.errors.append("stopped_after_consecutive_http_failures")
                break
            quota = min(per_keyword, self.settings.max_items_per_run - len(collected))
            taken = 0
            for page_number in range(1, self.settings.max_pages_per_keyword + 1):
                if taken >= quota or len(collected) >= self.settings.max_items_per_run:
                    break
                url = build_search_url(keyword, page_number)
                page_items = self._fetch_and_parse_search(result, url, keyword, page_number)
                for item in page_items:
                    if item.product_url in collected:
                        continue
                    collected[item.product_url] = item
                    taken += 1
                    if taken >= quota or len(collected) >= self.settings.max_items_per_run:
                        break

        if self.settings.fetch_product_details:
            self._enrich_details(result, collected)

        result.items = list(collected.values())
        logger.info("Live collect finished with %s items, %s skips", len(result.items), len(result.skips))
        return result

    def _robots_fetch(self, url: str, respect_robots: bool = False) -> tuple[int, str]:
        return self.fetch_text(url, respect_robots=respect_robots)

    def _fetch_and_parse_search(
        self,
        result: CrawlResult,
        url: str,
        keyword: str,
        page_number: int,
    ) -> list[ParsedItem]:
        decision = self.compliance.decide(url)
        if not decision.allowed:
            self._record_skip(result, url, decision.reason)
            return []
        try:
            status, html = self.fetch_text(url, respect_robots=True)
        except PermissionError as exc:
            self._record_skip(result, url, str(exc))
            return []
        except requests.Timeout:
            self._consecutive_failures += 1
            self._record_skip(result, url, "timeout")
            return []
        except requests.RequestException as exc:
            self._consecutive_failures += 1
            self._record_skip(result, url, f"http_error:{exc}")
            return []
        except Exception as exc:  # noqa: BLE001
            self._consecutive_failures += 1
            self._record_skip(result, url, f"fetch_error:{exc}")
            return []

        if status != 200:
            self._consecutive_failures += 1
            self._record_skip(result, url, f"http_status_{status}")
            return []

        blocked = has_captcha_or_block(html)
        if blocked:
            self._record_skip(result, url, blocked)
            result.errors.append(blocked)
            return []

        self._consecutive_failures = 0
        self._maybe_save_raw(url, html, f"search_{keyword}_{page_number}")
        items = parse_search_results(
            html,
            page_url=url,
            keyword=keyword,
            page_number=page_number,
        )
        if not items:
            self._record_skip(result, url, "structure_changed_or_empty")
        return items

    def _enrich_details(self, result: CrawlResult, collected: dict[str, ParsedItem]) -> None:
        for url, item in list(collected.items()):
            if self._consecutive_failures >= CONSECUTIVE_FAILURE_LIMIT:
                result.errors.append("detail_fetch_stopped_after_consecutive_failures")
                break
            decision = self.compliance.decide(url)
            if not decision.allowed:
                self._record_skip(result, url, decision.reason)
                continue
            try:
                status, html = self.fetch_text(url, respect_robots=True)
            except PermissionError as exc:
                self._record_skip(result, url, str(exc))
                continue
            except requests.Timeout:
                self._consecutive_failures += 1
                self._record_skip(result, url, "timeout")
                continue
            except requests.RequestException as exc:
                self._consecutive_failures += 1
                self._record_skip(result, url, f"http_error:{exc}")
                continue
            except Exception as exc:  # noqa: BLE001
                self._consecutive_failures += 1
                self._record_skip(result, url, f"fetch_error:{exc}")
                continue
            if status != 200:
                self._consecutive_failures += 1
                self._record_skip(result, url, f"http_status_{status}")
                continue
            blocked = has_captcha_or_block(html)
            if blocked:
                self._record_skip(result, url, blocked)
                continue
            self._consecutive_failures = 0
            self._maybe_save_raw(url, html, f"product_{url.rstrip('/').split('/')[-1]}")
            detail = parse_product_page(html, page_url=url)
            if detail is None:
                self._record_skip(result, url, "product_parse_failed")
                continue
            item.merge_from(detail)


def build_search_url(keyword: str, page_number: int) -> str:
    query: dict[str, str] = {"keyword": keyword}
    if page_number > 1:
        query["page"] = str(page_number)
    return f"{BASE_URL}/search?{urlencode(query)}"

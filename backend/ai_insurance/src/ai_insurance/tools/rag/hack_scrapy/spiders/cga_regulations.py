import re
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import scrapy

from hack_scrapy.items import RegulationPdfItem


_YEAR_RE = re.compile(r"(?<!\d)(\d{4})(?!\d)")


def _extract_year(text: str | None) -> int | None:
    if not text:
        return None
    years = [int(y) for y in _YEAR_RE.findall(text)]
    if not years:
        return None
    # If multiple years exist (rare), take the max as the most recent reference.
    return max(years)


def _drive_direct_download(url: str) -> str | None:
    """Convert a Drive view URL to a direct download URL.

    Accepts patterns:
    - https://drive.google.com/file/d/<ID>/view?...
    - https://drive.google.com/open?id=<ID>
    - https://drive.google.com/uc?id=<ID>&export=download
    """
    try:
        parsed = urlparse(url)
    except Exception:
        return None

    if parsed.netloc not in {"drive.google.com", "www.drive.google.com"}:
        return None

    file_id = None

    # /file/d/<id>/...
    m = re.search(r"/file/d/([^/]+)", parsed.path)
    if m:
        file_id = m.group(1)

    if not file_id:
        qs = parse_qs(parsed.query)
        if "id" in qs and qs["id"]:
            file_id = qs["id"][0]

    if not file_id:
        return None

    return f"https://drive.google.com/uc?export=download&id={file_id}"


class CgaRegulationsSpider(scrapy.Spider):
    name = "cga_regulations"
    custom_settings = {
        # Drive can be a bit sensitive; fewer parallel requests helps
        "CONCURRENT_REQUESTS_PER_DOMAIN": 4,
    }

    def __init__(self, start_url: str | None = None, min_year: int = 2025, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_urls = [start_url] if start_url else []
        self.min_year = int(min_year)
        self._existing_url_hashes: set[str] = set()
        self._seen_direct_urls: set[str] = set()

    def open_spider(self, spider):
        # If PDFs are already downloaded, skip re-scraping/re-downloading them.
        # Our pipeline names files with a stable suffix based on sha1(url)[:12].
        store = Path(self.settings.get("FILES_STORE", "pdf_files"))
        if not store.exists():
            return
        for pdf_path in store.glob("*.pdf"):
            stem = pdf_path.stem
            # Expected patterns:
            # - <hash>
            # - ..._<hash>
            if "_" in stem:
                maybe_hash = stem.split("_")[-1]
            else:
                maybe_hash = stem
            if re.fullmatch(r"[0-9a-f]{12}", maybe_hash):
                self._existing_url_hashes.add(maybe_hash)

    def start_requests(self):
        if not self.start_urls:
            raise RuntimeError(
                "Missing start_url. Example: scrapy crawl cga_regulations -a start_url=\"https://.../index.php?id=33&L=1\""
            )
        yield scrapy.Request(self.start_urls[0], callback=self.parse)

    def parse(self, response: scrapy.http.Response):
        # The regulations list is inside TYPO3SEARCH_begin/end and uses <p class="bodytext">.
        # We'll scan all anchors in that area and keep only Drive links where the surrounding text contains year>=min_year.

        for a in response.css('div#content-left-column-ar a[href*="drive.google.com"]'):
            href = a.attrib.get("href")
            if not href:
                continue

            direct = _drive_direct_download(href)
            if not direct:
                continue

            # Skip if we already processed this direct URL in this run
            if direct in self._seen_direct_urls:
                continue
            self._seen_direct_urls.add(direct)

            # Skip if already downloaded in a previous run (based on URL hash)
            url_hash = hashlib.sha1(direct.encode("utf-8")).hexdigest()[:12]
            if url_hash in self._existing_url_hashes:
                continue

            # Collect context: link text + adjacent paragraph text
            link_text = " ".join(a.css("::text").getall()).strip()
            parent_p_text = ""
            p = a.xpath("ancestor::p[1]")
            if p:
                parent_p_text = " ".join(p.xpath(".//text()[normalize-space()]" ).getall()).strip()

            # Use the fullest available text to detect year
            combined = (parent_p_text + " " + link_text).strip()
            year = _extract_year(combined)
            if year is None or year < self.min_year:
                continue

            title = link_text.strip() or combined

            yield RegulationPdfItem(
                year=year,
                title=title,
                page_url=response.url,
                link_text=link_text,
                drive_view_url=href,
                file_urls=[direct],
            )

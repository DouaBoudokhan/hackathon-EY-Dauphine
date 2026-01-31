import hashlib
import re

from itemadapter import ItemAdapter
from scrapy.pipelines.files import FilesPipeline


_INVALID_FILENAME_CHARS_RE = re.compile(r"[^A-Za-z0-9\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF _.-]+", re.UNICODE)


def _safe_filename(value: str, max_len: int = 140) -> str:
	value = value.strip()
	value = _INVALID_FILENAME_CHARS_RE.sub(" ", value)
	value = re.sub(r"\s+", " ", value).strip()
	value = value.replace(" ", "_")
	return value[:max_len] if len(value) > max_len else value


class PdfFilesPipeline(FilesPipeline):
	def file_path(self, request, response=None, info=None, *, item=None):
		adapter = ItemAdapter(item) if item is not None else None
		title = (adapter.get("title") if adapter else None) or ""
		year = adapter.get("year") if adapter else None

		url_hash = hashlib.sha1(request.url.encode("utf-8")).hexdigest()[:12]
		base = _safe_filename(title) if title else ""

		if base and year:
			filename = f"{year}_{base}_{url_hash}.pdf"
		elif base:
			filename = f"{base}_{url_hash}.pdf"
		else:
			filename = f"{url_hash}.pdf"

		return filename

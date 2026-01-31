BOT_NAME = "hack_scrapy"

SPIDER_MODULES = ["hack_scrapy.spiders"]
NEWSPIDER_MODULE = "hack_scrapy.spiders"

ROBOTSTXT_OBEY = True

# Keep it polite by default
CONCURRENT_REQUESTS = 8
DOWNLOAD_DELAY = 0.25

# Store downloaded PDFs here
FILES_STORE = "pdf_files"

# Google Drive typically responds with redirects (e.g., 303) before the actual file.
# Allow media pipelines (FilesPipeline) to follow those redirects.
MEDIA_ALLOW_REDIRECTS = True

ITEM_PIPELINES = {
    "hack_scrapy.pipelines.PdfFilesPipeline": 1,
}

# Some sites reject the default UA; you can override if needed.
USER_AGENT = "hack_scrapy (+https://example.invalid)"

# Avoid Telnet console noise
TELNETCONSOLE_ENABLED = False

LOG_LEVEL = "INFO"

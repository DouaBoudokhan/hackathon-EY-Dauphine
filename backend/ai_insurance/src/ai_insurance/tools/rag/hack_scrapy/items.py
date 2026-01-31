import scrapy


class RegulationPdfItem(scrapy.Item):
    year = scrapy.Field()
    title = scrapy.Field()
    page_url = scrapy.Field()
    link_text = scrapy.Field()
    drive_view_url = scrapy.Field()
    file_urls = scrapy.Field()  # used by FilesPipeline
    files = scrapy.Field()  # populated by FilesPipeline

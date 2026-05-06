import os

BOT_NAME = 'financial_analysis'

SPIDER_MODULES = ['financial_analysis.spiders']
NEWSPIDER_MODULE = 'financial_analysis.spiders'

# 遵守robots.txt - 大多数金融数据网站不限制爬虫
ROBOTSTXT_OBEY = False

# 请求配置
DEFAULT_REQUEST_HEADERS = {
    'Accept': 'text/html,application/json,text/plain,*/*',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Referer': 'https://finance.sina.com.cn/',
    'Connection': 'keep-alive',
}

# 中间件
DOWNLOADER_MIDDLEWARES = {
    'financial_analysis.middlewares.RandomUserAgentMiddleware': 100,
    # 'financial_analysis.middlewares.SeleniumMiddleware': 300,  # 按需启用
}

# 管道
ITEM_PIPELINES = {
    'financial_analysis.pipelines.data_cleaning.StockCleaningPipeline': 200,
    'financial_analysis.pipelines.data_cleaning.FinancialReportCleaningPipeline': 300,
    'financial_analysis.pipelines.data_cleaning.IndicatorCleaningPipeline': 350,
    'financial_analysis.pipelines.csv_export.CsvExportPipeline': 500,
}

# 爬取控制
DOWNLOAD_DELAY = 1.5        # 下载延迟(秒)
CONCURRENT_REQUESTS = 4     # 并发请求数
CONCURRENT_REQUESTS_PER_DOMAIN = 2
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 2.0
AUTOTHROTTLE_MAX_DELAY = 10.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0

# 重试设置
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429]

# 缓存（开发调试用）
HTTPCACHE_ENABLED = True
HTTPCACHE_EXPIRATION_SECS = 86400  # 缓存24小时
HTTPCACHE_DIR = 'httpcache'

# 输出目录
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output')

# 数据源配置
SINA_FINANCE = {
    'STOCK_LIST_URL': 'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData',
    'FINANCIAL_REPORT_API': 'https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022',
    'FINANCIAL_INDICATOR_URL': 'https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialGuideLine/stockid/{stockid}/displaytype/4.phtml',
    'FINANCIAL_SUMMARY_URL': 'https://money.finance.sina.com.cn/corp/go.php/vFD_FinanceSummary/stockid/{stockid}.phtml',
    'INDUSTRY_CLASSIFICATION_URL': 'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getIndustry',
}

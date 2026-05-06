import os
import csv
import logging
from itemadapter import ItemAdapter
from scrapy.exporters import CsvItemExporter
from datetime import datetime

logger = logging.getLogger(__name__)


class CsvExportPipeline:
    """CSV导出管道 - 按数据类型分别输出到不同CSV文件"""

    # 各数据类型的文件配置
    EXPORT_CONFIG = {
        'stock_list': {
            'filename': 'stock_list.csv',
            'fields': ['stock_code', 'stock_name', 'exchange', 'industry',
                       'industry_code', 'total_market_cap', 'total_shares']
        },
        'financial_report': {
            'filename': 'financial_reports.csv',
            'fields': ['stock_code', 'stock_name', 'report_type', 'report_date',
                       'fiscal_year', 'fiscal_quarter', 'items']
        },
        'financial_indicator': {
            'filename': 'financial_indicators.csv',
            'fields': ['stock_code', 'stock_name', 'industry', 'report_date',
                       'fiscal_year', 'fiscal_quarter',
                       'roe', 'roa', 'gross_profit_margin', 'net_profit_margin',
                       'current_ratio', 'quick_ratio', 'debt_to_assets',
                       'revenue_growth', 'net_profit_growth', 'total_asset_growth',
                       'eps', 'net_asset_per_share', 'operating_cf_per_share',
                       'inventory_turnover', 'receivables_turnover']
        }
    }

    def __init__(self, output_dir):
        self.output_dir = output_dir
        self.exporters = {}
        self.files = {}

    @classmethod
    def from_crawler(cls, crawler):
        return cls(output_dir=crawler.settings.get('OUTPUT_DIR', 'output'))

    def open_spider(self, spider):
        """Spider启动时初始化CSV导出器"""
        spider_name = spider.name
        if spider_name not in self.EXPORT_CONFIG:
            return

        config = self.EXPORT_CONFIG[spider_name]
        os.makedirs(self.output_dir, exist_ok=True)

        filepath = os.path.join(self.output_dir, config['filename'])
        f = open(filepath, 'wb')
        self.files[spider_name] = f

        exporter = CsvItemExporter(f, fields_to_export=config['fields'],
                                   encoding='utf-8-sig')
        exporter.start_exporting()
        self.exporters[spider_name] = exporter

    def process_item(self, item, spider):
        """处理并导出item"""
        spider_name = spider.name
        if spider_name not in self.exporters:
            return item

        adapter = ItemAdapter(item)

        # 对于financial_report，展开items dict到扁平字段
        if spider_name == 'financial_report':
            items_dict = adapter.get('items', {})
            if isinstance(items_dict, dict):
                for key, value in items_dict.items():
                    adapter[key] = value
            # 清空原items字段（已被展开）
            adapter.pop('items', None)

        self.exporters[spider_name].export_item(item)
        return item

    def close_spider(self, spider):
        """Spider关闭时关闭CSV导出器"""
        spider_name = spider.name
        if spider_name in self.exporters:
            self.exporters[spider_name].finish_exporting()
            self.files[spider_name].close()
            filepath = os.path.join(self.output_dir,
                                    self.EXPORT_CONFIG[spider_name]['filename'])
            logger.info(f"数据已导出至: {filepath}")

"""财务数据爬虫 - 获取A股上市公司三大财务报表"""

import re
import json
import logging
import scrapy
from urllib.parse import urlencode
from financial_analysis.items import FinancialReportItem

logger = logging.getLogger(__name__)


class FinancialReportSpider(scrapy.Spider):
    """抓取A股上市公司资产负债表、利润表、现金流量表"""

    name = 'financial_report'
    allowed_domains = ['quotes.sina.cn', 'vip.stock.finance.sina.com.cn',
                       'money.finance.sina.com.cn']
    custom_settings = {
        'CONCURRENT_REQUESTS': 2,
        'DOWNLOAD_DELAY': 2.0,
    }

    # 报表类型映射
    REPORT_TYPES = {
        'fzb': 'balance_sheet',     # 资产负债表
        'lrb': 'income_statement',  # 利润表
        'llb': 'cash_flow',         # 现金流量表
    }

    # 新浪移动API base URL
    API_BASE = 'https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022'

    def __init__(self, stock_codes=None, report_types=None, *args, **kwargs):
        """
        Args:
            stock_codes: 股票代码列表，为空则从stock_list.csv读取
            report_types: 报表类型列表，默认全部
        """
        super().__init__(*args, **kwargs)
        self.stock_codes = stock_codes or []
        self.report_types = report_types or list(self.REPORT_TYPES.keys())

    def start_requests(self):
        """从stock_list输出文件读取股票代码并发起请求"""
        if not self.stock_codes:
            self.stock_codes = self._load_stock_codes()

        if not self.stock_codes:
            logger.error("未找到股票代码列表，请先运行 stock_list spider")
            return

        logger.info(f"共 {len(self.stock_codes)} 只股票待爬取")

        for code in self.stock_codes:
            for rtype in self.report_types:
                yield self._build_request(code, rtype)

    def _build_request(self, stock_code, report_type):
        """构建财务数据请求"""
        # 确定交易所前缀
        prefix = self._get_exchange_prefix(stock_code)
        stock_with_prefix = f"{prefix}{stock_code}"

        params = {
            'stock': stock_with_prefix,
            'type': report_type,
        }
        url = f"{self.API_BASE}?{urlencode(params)}"

        return scrapy.Request(
            url=url,
            callback=self.parse_financial_report,
            meta={
                'stock_code': stock_code,
                'report_type': report_type,
                'report_type_name': self.REPORT_TYPES.get(report_type, report_type),
            },
            headers={
                'Referer': 'https://quotes.sina.cn/',
                'Accept': 'application/json, text/plain, */*',
            },
            errback=self._api_fallback
        )

    def _get_exchange_prefix(self, stock_code):
        """根据股票代码判断交易所前缀"""
        code = str(stock_code).zfill(6)
        if code.startswith('6'):
            return 'sh'
        elif code.startswith('0') or code.startswith('3'):
            return 'sz'
        elif code.startswith('4') or code.startswith('8'):
            return 'bj'
        return 'sh'

    def parse_financial_report(self, response):
        """解析从API获取的财务数据JSON"""
        stock_code = response.meta['stock_code']
        report_type = response.meta['report_type']
        report_type_name = response.meta['report_type_name']

        body = response.text.strip()
        if not body:
            logger.warning(f"{stock_code} {report_type_name} - 数据为空")
            return

        # 尝试解析JSON（API返回可能包含JSONP包装）
        data = self._parse_json_response(body)
        if not data:
            logger.warning(f"{stock_code} {report_type_name} - JSON解析失败")
            # 备选：使用HTML方式爬取
            yield from self._html_fallback(stock_code, report_type_name)
            return

        # 解析财务报告数据
        # API返回格式通常为: {result: {data: {report: [...], ...}}}
        reports = self._extract_reports(data, report_type_name)
        if not reports:
            logger.info(f"{stock_code} {report_type_name} - 无财务数据")
            return

        logger.info(f"{stock_code} {report_type_name} - 获取到 {len(reports)} 期数据")

        for report in reports:
            item = self._build_financial_report_item(
                stock_code, report_type_name, report)
            if item:
                yield item

    def _parse_json_response(self, body):
        """解析API返回的JSON数据（处理JSONP格式）"""
        try:
            # 尝试直接解析
            return json.loads(body)
        except json.JSONDecodeError:
            pass

        # 尝试处理JSONP格式: callback(...)
        try:
            # 查找第一个 ( 和最后一个 ) 之间的内容
            start = body.index('(') + 1
            end = body.rindex(')')
            return json.loads(body[start:end])
        except (ValueError, json.JSONDecodeError):
            return None

    def _extract_reports(self, data, report_type_name):
        """从API返回的数据中提取报告列表"""
        try:
            # 尝试不同层级的数据结构
            if isinstance(data, dict):
                result = data.get('result') or data
                if isinstance(result, dict):
                    result_data = result.get('data') or result
                    if isinstance(result_data, dict):
                        reports = result_data.get('report') or result_data.get('data') or result_data
                        if isinstance(reports, list):
                            return reports
                        # 可能直接是items
                        items = result_data.get('items')
                        if isinstance(items, list):
                            return items
            return []
        except Exception as e:
            logger.error(f"提取报告数据失败: {e}")
            return []

    def _build_financial_report_item(self, stock_code, report_type, report):
        """构建FinancialReportItem"""
        try:
            item = FinancialReportItem()
            item['stock_code'] = stock_code
            item['stock_name'] = report.get('stock_name', report.get('name', ''))
            item['report_type'] = report_type

            # 获取报告日期
            report_date = (report.get('end_date') or report.get('report_date')
                           or report.get('date') or report.get('reportdate', ''))
            item['report_date'] = str(report_date).strip() if report_date else ''

            # 提取年份和季度
            date_str = item['report_date']
            year_match = re.search(r'(\d{4})', date_str)
            item['fiscal_year'] = int(year_match.group(1)) if year_match else 0
            month_match = re.search(r'-(\d{2})', date_str)
            if month_match:
                month = int(month_match.group(1))
                item['fiscal_quarter'] = (month + 2) // 3
            else:
                item['fiscal_quarter'] = 4  # 默认为年报

            item['currency'] = 'CNY'
            item['data_source'] = 'sina_finance'

            # 提取财务数据项 - 根据不同API返回格式处理
            raw_items = self._extract_financial_items(report)
            item['items'] = raw_items

            return item
        except Exception as e:
            logger.error(f"构建报表Item失败: {e}")
            return None

    def _extract_financial_items(self, report):
        """从报告中提取各项财务数据"""
        items = {}

        # 尝试不同可能的字段名
        for field in ['data', 'items', 'report_data', 'finance']:
            if field in report and isinstance(report[field], (list, dict)):
                data = report[field]
                if isinstance(data, list):
                    for entry in data:
                        if isinstance(entry, dict):
                            name = entry.get('name') or entry.get('item') or entry.get('key', '')
                            value = entry.get('value') or entry.get('amount') or entry.get('val', '')
                            if name:
                                items[name] = value
                elif isinstance(data, dict):
                    items.update(data)

        # 如果report本身就是键值对
        for key in ['symbol', 'stock_name', 'name', 'end_date', 'report_date',
                     'date', 'reporttype', 'type', 'currency', 'data_source']:
            report.pop(key, None)

        # 剩余字段作为财务数据
        for key, value in report.items():
            if key not in items and not key.startswith('_'):
                try:
                    float(value)
                    items[key] = value
                except (ValueError, TypeError):
                    pass

        return items

    def _api_fallback(self, failure):
        """API请求失败时的备用方法"""
        stock_code = failure.request.meta['stock_code']
        report_type_name = failure.request.meta['report_type_name']
        logger.info(f"{stock_code} {report_type_name} - API请求失败，尝试HTML方式")
        return self._html_fallback(stock_code, report_type_name)

    def _html_fallback(self, stock_code, report_type_name):
        """备用：从HTML页面爬取财务数据"""
        url = self._build_html_url(stock_code, report_type_name)
        if url:
            yield scrapy.Request(
                url=url,
                callback=self.parse_html_report,
                meta={
                    'stock_code': stock_code,
                    'report_type_name': report_type_name,
                },
                headers={
                    'Referer': 'https://finance.sina.com.cn/',
                }
            )

    def _build_html_url(self, stock_code, report_type_name):
        """构建HTML版财报URL"""
        type_paths = {
            'balance_sheet': 'vFD_BalanceSheet',
            'income_statement': 'vFD_ProfitStatement',
            'cash_flow': 'vFD_CashFlow',
        }
        page_type = type_paths.get(report_type_name)
        if not page_type:
            return None
        return (f'https://vip.stock.finance.sina.com.cn/corp/go.php/'
                f'{page_type}/stockid/{stock_code}/ctrl/part/displaytype/4.phtml')

    def parse_html_report(self, response):
        """解析HTML格式的财务数据（备选方案）"""
        stock_code = response.meta['stock_code']
        report_type_name = response.meta['report_type_name']

        # 查找数据表格
        tables = response.css('table')
        if not tables:
            logger.warning(f"{stock_code} {report_type_name} - HTML页面无数据表格")
            return

        # 尝试解析表格
        # 注意：这需要根据实际HTML结构调整，这里提供基本框架
        logger.info(f"{stock_code} {report_type_name} - HTML页面表格数: {len(tables)}")

    def _load_stock_codes(self):
        """从之前保存的stock_list.csv读取股票代码"""
        import os
        csv_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            'output', 'stock_list.csv'
        )
        if not os.path.exists(csv_path):
            return []

        codes = []
        with open(csv_path, 'r', encoding='utf-8') as f:
            import csv
            reader = csv.DictReader(f)
            for row in reader:
                code = row.get('stock_code', '').strip()
                if code:
                    codes.append(code)
        return codes

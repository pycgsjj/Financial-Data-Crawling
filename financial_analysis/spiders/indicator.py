"""财务指标爬虫 - 获取A股上市公司核心财务指标(ROE、流动比率等)"""

import re
import csv
import json
import logging
import scrapy
from urllib.parse import urlencode
from datetime import datetime
from financial_analysis.items import FinancialIndicatorItem

logger = logging.getLogger(__name__)


class FinancialIndicatorSpider(scrapy.Spider):
    """抓取A股上市公司核心财务指标（盈利能力、偿债能力、成长能力等）"""

    name = 'financial_indicator'
    allowed_domains = ['money.finance.sina.com.cn', 'vip.stock.finance.sina.com.cn',
                       'quotes.sina.cn']
    custom_settings = {
        'CONCURRENT_REQUESTS': 2,
        'DOWNLOAD_DELAY': 2.0,
    }

    # 新浪财务指标API
    API_URL = 'https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022'
    INDICATOR_API_URL = 'https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialGuideLine/stockid/{stockid}/displaytype/4.phtml'

    def __init__(self, stock_codes=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stock_codes = stock_codes or []

    def start_requests(self):
        """发起财务指标爬取请求"""
        if not self.stock_codes:
            self.stock_codes = self._load_stock_codes()

        if not self.stock_codes:
            logger.error("未找到股票代码列表，请先运行 stock_list spider")
            return

        logger.info(f"财务指标爬取: 共 {len(self.stock_codes)} 只股票")

        for code in self.stock_codes:
            # 优先使用API方式获取
            prefix = self._get_exchange_prefix(code)
            params = {
                'stock': f"{prefix}{code}",
                'type': 'cwzb',  # 财务指标
            }
            url = f"{self.API_URL}?{urlencode(params)}"
            yield scrapy.Request(
                url=url,
                callback=self.parse_indicator_api,
                meta={'stock_code': code, 'exchange': prefix},
                headers={
                    'Referer': 'https://finance.sina.com.cn/',
                    'Accept': 'application/json, text/plain, */*',
                },
                errback=self._handle_api_error
            )

    def parse_indicator_api(self, response):
        """解析财务指标API返回的JSON数据"""
        stock_code = response.meta['stock_code']
        body = response.text.strip()

        if not body:
            logger.warning(f"{stock_code} - 指标API返回空数据")
            yield from self._scrape_indicator_page(stock_code)
            return

        data = self._parse_json_response(body)
        if not data:
            logger.warning(f"{stock_code} - 指标API JSON解析失败")
            yield from self._scrape_indicator_page(stock_code)
            return

        # 提取指标数据
        reports = self._extract_indicator_data(data)
        if not reports:
            logger.info(f"{stock_code} - 无指标数据")
            return

        # 获取行业信息
        industry = self._get_stock_industry(stock_code)

        for report in reports:
            item = self._build_indicator_item(stock_code, industry, report)
            if item:
                yield item

    def _scrape_indicator_page(self, stock_code):
        """备选：从HTML页面爬取财务指标"""
        url = self.INDICATOR_API_URL.format(stockid=stock_code)
        yield scrapy.Request(
            url=url,
            callback=self.parse_indicator_page,
            meta={'stock_code': stock_code},
            headers={
                'Referer': 'https://finance.sina.com.cn/',
            }
        )

    def parse_indicator_page(self, response):
        """解析财务指标HTML页面"""
        stock_code = response.meta['stock_code']
        industry = self._get_stock_industry(stock_code)
        logger.info(f"{stock_code} - 解析指标HTML页面")

        try:
            from bs4 import BeautifulSoup
        except ImportError:
            logger.error("需要安装BeautifulSoup: pip install beautifulsoup4")
            return

        soup = BeautifulSoup(response.text, 'html.parser')

        # 查找数据表格 - 新浪财务指标页面使用表格展示数据
        tables = soup.find_all('table')
        if not tables:
            logger.warning(f"{stock_code} - 未找到指标数据表格")
            return

        # 简单的指标提取逻辑
        # 实际使用时需要根据页面结构调整
        for table in tables:
            rows = table.find_all('tr')
            if not rows:
                continue

            # 第一行通常为表头（报告期）
            header_row = rows[0]
            headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]

            # 数据行
            for row in rows[1:]:
                cells = row.find_all(['td', 'th'])
                if len(cells) < 2:
                    continue
                indicator_name = cells[0].get_text(strip=True)
                for i, cell in enumerate(cells[1:], 1):
                    if i < len(headers):
                        report_date = headers[i]
                        value = cell.get_text(strip=True)
                        yield from self._process_indicator_value(
                            stock_code, industry, indicator_name, report_date, value
                        )

    def _process_indicator_value(self, stock_code, industry, indicator_name,
                                  report_date, value):
        """处理单个指标值"""
        if not value or value in ('--', '-', ''):
            return

        try:
            value = float(value.replace('%', '').replace('％', '').strip())
        except (ValueError, TypeError):
            return

        item = FinancialIndicatorItem()
        item['stock_code'] = stock_code
        item['industry'] = industry
        item['report_date'] = report_date.strip()

        # 提取年份
        year_match = re.search(r'(\d{4})', report_date)
        item['fiscal_year'] = int(year_match.group(1)) if year_match else 0

        # 根据指标名称映射到字段
        mapping = {
            '净资产收益率': ('roe', value),
            '净资产收益率(%)': ('roe', value),
            '总资产利润率': ('roa', value),
            '销售毛利率': ('gross_profit_margin', value),
            '销售净利率': ('net_profit_margin', value),
            '毛利率': ('gross_profit_margin', value),
            '净利率': ('net_profit_margin', value),
            '流动比率': ('current_ratio', value),
            '速动比率': ('quick_ratio', value),
            '资产负债率': ('debt_to_assets', value),
            '营业收入增长率': ('revenue_growth', value),
            '净利润增长率': ('net_profit_growth', value),
            '总资产增长率': ('total_asset_growth', value),
            '基本每股收益': ('eps', value),
            '每股净资产': ('net_asset_per_share', value),
            '每股经营现金流': ('operating_cf_per_share', value),
            '存货周转率': ('inventory_turnover', value),
            '应收账款周转率': ('receivables_turnover', value),
        }

        field_name = mapping.get(indicator_name, (None, None))[0]
        if field_name:
            item[field_name] = value

        yield item

    def _parse_json_response(self, body):
        """解析JSON响应"""
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            pass
        try:
            start = body.index('(') + 1
            end = body.rindex(')')
            return json.loads(body[start:end])
        except (ValueError, json.JSONDecodeError):
            return None

    def _extract_indicator_data(self, data):
        """从API返回中提取指标数据"""
        try:
            result = data.get('result') or data
            if isinstance(result, dict):
                result_data = result.get('data') or result
                if isinstance(result_data, dict):
                    reports = result_data.get('report') or result_data.get('data') or []
                    if isinstance(reports, list):
                        return reports
            return []
        except Exception:
            return []

    def _build_indicator_item(self, stock_code, industry, report):
        """构建指标Item"""
        try:
            item = FinancialIndicatorItem()
            item['stock_code'] = stock_code
            item['stock_name'] = report.get('stock_name', report.get('name', ''))
            item['industry'] = industry

            report_date = (report.get('end_date') or report.get('report_date')
                           or report.get('date', ''))
            item['report_date'] = str(report_date).strip() if report_date else ''

            year_match = re.search(r'(\d{4})', item['report_date'])
            item['fiscal_year'] = int(year_match.group(1)) if year_match else 0

            month_match = re.search(r'-(\d{2})', item['report_date'])
            if month_match:
                month = int(month_match.group(1))
                item['fiscal_quarter'] = (month + 2) // 3
            else:
                item['fiscal_quarter'] = 4

            # 提取指标值
            indicators = report.get('data') or report.get('items') or report
            if isinstance(indicators, list):
                for ind in indicators:
                    if isinstance(ind, dict):
                        name = ind.get('name', '')
                        value = ind.get('value', '')
                        self._set_indicator_field(item, name, value)
            elif isinstance(indicators, dict):
                for name, value in indicators.items():
                    if name not in ('stock_name', 'end_date', 'report_date', 'date', 'symbol'):
                        self._set_indicator_field(item, name, value)

            return item
        except Exception as e:
            logger.error(f"构建指标Item失败: {e}")
            return None

    def _set_indicator_field(self, item, name, value):
        """根据指标名称设置对应的字段"""
        try:
            value = float(str(value).replace('%', '').replace('％', '').strip())
        except (ValueError, TypeError):
            return

        indicator_map = {
            'roe': 'roe', '净资产收益率': 'roe',
            'roa': 'roa', '总资产利润率': 'roa', '总资产净利率': 'roa',
            'gross_profit_margin': 'gross_profit_margin', '销售毛利率': 'gross_profit_margin',
            'net_profit_margin': 'net_profit_margin', '销售净利率': 'net_profit_margin',
            'current_ratio': 'current_ratio', '流动比率': 'current_ratio',
            'quick_ratio': 'quick_ratio', '速动比率': 'quick_ratio',
            'debt_to_assets': 'debt_to_assets', '资产负债率': 'debt_to_assets',
            'revenue_growth': 'revenue_growth', '营业收入增长率': 'revenue_growth',
            'net_profit_growth': 'net_profit_growth', '净利润增长率': 'net_profit_growth',
            'total_asset_growth': 'total_asset_growth', '总资产增长率': 'total_asset_growth',
            'eps': 'eps', '基本每股收益': 'eps', '每股收益': 'eps',
            'net_asset_per_share': 'net_asset_per_share', '每股净资产': 'net_asset_per_share',
            'operating_cf_per_share': 'operating_cf_per_share', '每股经营现金流': 'operating_cf_per_share',
            'inventory_turnover': 'inventory_turnover', '存货周转率': 'inventory_turnover',
            'receivables_turnover': 'receivables_turnover', '应收账款周转率': 'receivables_turnover',
        }

        field = indicator_map.get(name)
        if field and field in item.fields:
            item[field] = value

    def _get_exchange_prefix(self, stock_code):
        """获取交易所前缀"""
        code = str(stock_code).zfill(6)
        if code.startswith('6'):
            return 'sh'
        elif code.startswith(('0', '3')):
            return 'sz'
        elif code.startswith(('4', '8')):
            return 'bj'
        return 'sh'

    def _handle_api_error(self, failure):
        """API错误回调"""
        stock_code = failure.request.meta['stock_code']
        logger.warning(f"{stock_code} - API请求错误: {failure.value}")
        return self._scrape_indicator_page(stock_code)

    def _get_stock_industry(self, stock_code):
        """从缓存获取股票行业信息"""
        # 从stock_list.csv读取行业信息
        try:
            import os
            csv_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(
                    os.path.abspath(__file__)))),
                'output', 'stock_list.csv'
            )
            if os.path.exists(csv_path):
                with open(csv_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        if row.get('stock_code', '').strip() == stock_code:
                            return row.get('industry', '')
        except Exception:
            pass
        return ''

    def _load_stock_codes(self):
        """从stock_list.csv读取股票代码"""
        import os
        csv_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)))),
            'output', 'stock_list.csv'
        )
        if not os.path.exists(csv_path):
            return []

        codes = []
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                code = row.get('stock_code', '').strip()
                if code:
                    codes.append(code)
        return codes

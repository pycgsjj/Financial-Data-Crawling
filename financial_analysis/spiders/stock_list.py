"""A股上市公司列表爬虫 - 从新浪财经获取所有A股股票基本信息"""

import json
import logging
import scrapy
from urllib.parse import urlencode
from financial_analysis.items import StockListItem

logger = logging.getLogger(__name__)


class StockListSpider(scrapy.Spider):
    """获取A股全市场股票列表及基本信息"""

    name = 'stock_list'
    allowed_domains = ['vip.stock.finance.sina.com.cn', 'finance.sina.com.cn']
    custom_settings = {
        'CONCURRENT_REQUESTS': 1,
        'DOWNLOAD_DELAY': 1.0,
    }

    # 沪深A股 + 科创板 + 北交所
    STOCK_NODES = {
        'sh_a': '沪市A股',          # 上海主板
        'sz_a': '深市A股',          # 深圳主板
        'cyb': '创业板',             # 创业板
        'kcb': '科创板',             # 科创板
        'bj_a': '北交所A股',         # 北交所
    }
    MAX_PAGES_PER_NODE = 5  # 每板块最多取5页（约500只股票）

    def start_requests(self):
        """逐板块获取A股列表"""
        for node, name in self.STOCK_NODES.items():
            yield self._make_list_request(node, name, page=1)

    def parse_stock_list(self, response):
        """解析股票列表JSON"""
        node_name = response.meta['node_name']
        body = response.text.strip()

        if not body:
            logger.warning(f"{node_name} - 返回数据为空")
            return

        try:
            # Sina API返回的不是标准JSON，最外层有括号包裹，类似JSONP
            # 需要去掉可能的非JSON前缀
            if body.startswith('('):
                body = body[1:-1]
            data = json.loads(body)
        except json.JSONDecodeError as e:
            logger.error(f"{node_name} - JSON解析失败: {e}")
            logger.debug(f"原始数据前200字符: {body[:200]}")
            return

        if not isinstance(data, list):
            logger.warning(f"{node_name} - 返回数据类型异常: {type(data)}")
            return

        logger.info(f"{node_name} - 获取到 {len(data)} 只股票")

        for item in data:
            try:
                symbol = item.get('symbol', '')
                stock_item = StockListItem()
                # 从 symbol 提取股票代码（去掉交易所前缀）
                code = item.get('code', '') or symbol[2:] if len(symbol) > 2 else symbol
                stock_item['stock_code'] = str(code).zfill(6)
                stock_item['stock_name'] = item.get('name', '')
                # 从 symbol 前缀提取交易所 (sh/sz/bj)
                exchange = symbol[:2].lower() if len(symbol) >= 2 else ''
                stock_item['exchange'] = exchange if exchange in ('sh', 'sz', 'bj') else ''
                stock_item['industry'] = item.get('industry', '')
                industry_code = item.get('industry_code', '') or ''
                stock_item['industry_code'] = industry_code.split(',')[0] if industry_code else ''
                # 市值和股本
                stock_item['total_market_cap'] = self._safe_float(
                    item.get('mktcap') or item.get('marketCapital'))
                stock_item['total_shares'] = self._safe_float(
                    item.get('nmc') or item.get('totals'))
                yield stock_item
            except Exception as e:
                logger.warning(f"解析股票项失败: {e}, item={item}")

        # 分页：如果本次返回了 100 条，继续取下一页（不超过最大页数限制）
        page = response.meta.get('page', 1)
        if len(data) == 100 and page < self.MAX_PAGES_PER_NODE:
            next_page = page + 1
            yield self._make_list_request(
                response.meta['node'],
                response.meta['node_name'],
                next_page
            )

    def _make_list_request(self, node, node_name, page):
        """构建股票列表请求"""
        params = {
            'page': page,
            'num': 100,
            'sort': 'symbol',
            'asc': 1,
            'node': node,
            '_s_r_a': 'page',
        }
        url = 'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?' + urlencode(params)
        return scrapy.Request(
            url=url,
            callback=self.parse_stock_list,
            meta={'node': node, 'node_name': node_name, 'page': page},
            headers={
                'Referer': 'https://vip.stock.finance.sina.com.cn/mkt/',
            }
        )

    def _safe_float(self, value):
        """安全转换为float"""
        if value is None:
            return 0.0
        try:
            value = str(value).replace(',', '').replace('亿', '').strip()
            return float(value) if value else 0.0
        except (ValueError, TypeError):
            return 0.0

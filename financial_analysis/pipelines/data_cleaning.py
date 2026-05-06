import re
import logging
from itemadapter import ItemAdapter

logger = logging.getLogger(__name__)


class StockCleaningPipeline:
    """股票基本信息清洗管道"""

    def process_item(self, item, spider):
        if spider.name != 'stock_list':
            return item

        adapter = ItemAdapter(item)

        # 清洗股票代码：确保6位数字
        code = adapter.get('stock_code', '')
        if code:
            code = re.sub(r'\D', '', str(code)).zfill(6)[:6]
            adapter['stock_code'] = code

        # 清洗股票名称
        name = adapter.get('stock_name', '')
        if name:
            adapter['stock_name'] = str(name).strip()

        # 清洗交易所代码
        exchange = adapter.get('exchange', '')
        if exchange:
            exchange = str(exchange).strip().lower()
            if exchange in ('sh', 'sz', 'bj'):
                adapter['exchange'] = exchange
            else:
                adapter['exchange'] = exchange

        # 清洗行业名称
        industry = adapter.get('industry', '')
        if industry:
            adapter['industry'] = str(industry).strip()

        # 清洗数值字段
        for field in ['total_market_cap', 'total_shares']:
            val = adapter.get(field)
            if val is not None:
                try:
                    adapter[field] = float(val)
                except (ValueError, TypeError):
                    adapter[field] = 0.0

        return item


class FinancialReportCleaningPipeline:
    """财务报表数据清洗管道"""

    # 关键财务科目映射（中文 -> 英文标识）
    KEY_ITEMS_MAP = {
        # 资产负债表
        '货币资金': 'cash_and_equivalents',
        '应收账款': 'accounts_receivable',
        '存货': 'inventory',
        '流动资产合计': 'total_current_assets',
        '固定资产': 'fixed_assets',
        '无形资产': 'intangible_assets',
        '长期股权投资': 'long_term_equity_investment',
        '非流动资产合计': 'total_non_current_assets',
        '资产总计': 'total_assets',
        '短期借款': 'short_term_borrowings',
        '应付账款': 'accounts_payable',
        '流动负债合计': 'total_current_liabilities',
        '长期借款': 'long_term_borrowings',
        '非流动负债合计': 'total_non_current_liabilities',
        '负债合计': 'total_liabilities',
        '归属于母公司股东权益合计': 'equity_parent',
        '少数股东权益': 'minority_interest',
        '股东权益合计': 'total_equity',
        '负债和股东权益总计': 'total_liabilities_and_equity',
        # 利润表
        '营业总收入': 'revenue',
        '营业收入': 'operating_revenue',
        '营业总成本': 'total_operating_cost',
        '营业成本': 'operating_cost',
        '销售费用': 'selling_expenses',
        '管理费用': 'admin_expenses',
        '研发费用': 'rd_expenses',
        '财务费用': 'financial_expenses',
        '投资收益': 'investment_income',
        '营业利润': 'operating_profit',
        '利润总额': 'total_profit',
        '所得税费用': 'income_tax',
        '归属于母公司所有者的净利润': 'net_profit_parent',
        '净利润': 'net_profit',
        '扣除非经常性损益后的净利润': 'adjusted_net_profit',
        # 现金流量表
        '经营活动产生的现金流量净额': 'operating_cash_flow',
        '投资活动产生的现金流量净额': 'investing_cash_flow',
        '筹资活动产生的现金流量净额': 'financing_cash_flow',
        '现金及现金等价物净增加额': 'net_cash_increase',
        '期初现金及现金等价物余额': 'beginning_cash',
        '期末现金及现金等价物余额': 'ending_cash',
    }

    def process_item(self, item, spider):
        if spider.name != 'financial_report':
            return item

        adapter = ItemAdapter(item)

        # 清洗股票代码
        code = adapter.get('stock_code', '')
        if code:
            adapter['stock_code'] = re.sub(r'\D', '', str(code)).zfill(6)[:6]

        # 标准化报表类型
        rtype = adapter.get('report_type', '')
        valid_types = {'balance_sheet', 'income_statement', 'cash_flow'}
        if rtype not in valid_types:
            logger.warning(f"未知报表类型: {rtype}")
            return item

        # 处理报告日期
        report_date = adapter.get('report_date', '')
        if report_date:
            report_date = str(report_date).strip()
            adapter['report_date'] = report_date
            # 尝试提取年份和季度
            year_match = re.search(r'(\d{4})', report_date)
            if year_match:
                adapter['fiscal_year'] = int(year_match.group(1))
            month_match = re.search(r'-(\d{2})', report_date)
            if month_match:
                month = int(month_match.group(1))
                adapter['fiscal_quarter'] = (month + 2) // 3

        # 解析并清洗财务数据项
        raw_items = adapter.get('items', {})
        if raw_items:
            cleaned = {}
            for key, value in raw_items.items():
                key = str(key).strip()
                # 翻译科目名
                eng_key = self.KEY_ITEMS_MAP.get(key, key)
                try:
                    cleaned[eng_key] = float(value) if value else 0.0
                except (ValueError, TypeError):
                    cleaned[eng_key] = 0.0
            adapter['items'] = cleaned

        return item


class IndicatorCleaningPipeline:
    """财务指标清洗管道"""

    def process_item(self, item, spider):
        if spider.name != 'financial_indicator':
            return item

        adapter = ItemAdapter(item)

        # 清洗股票代码
        code = adapter.get('stock_code', '')
        if code:
            adapter['stock_code'] = re.sub(r'\D', '', str(code)).zfill(6)[:6]

        # 处理报告日期
        report_date = adapter.get('report_date', '')
        if report_date:
            report_date = str(report_date).strip()
            adapter['report_date'] = report_date
            year_match = re.search(r'(\d{4})', report_date)
            if year_match:
                adapter['fiscal_year'] = int(year_match.group(1))

        # 确保所有数值字段为float
        numeric_fields = [
            'roe', 'roa', 'gross_profit_margin', 'net_profit_margin',
            'current_ratio', 'quick_ratio', 'debt_to_assets',
            'revenue_growth', 'net_profit_growth', 'total_asset_growth',
            'eps', 'net_asset_per_share', 'operating_cf_per_share',
            'inventory_turnover', 'receivables_turnover',
        ]
        for field in numeric_fields:
            val = adapter.get(field)
            if val is not None:
                try:
                    # 有些指标可能包含%号
                    val = str(val).replace('%', '').replace('％', '').strip()
                    adapter[field] = float(val) if val else 0.0
                except (ValueError, TypeError):
                    adapter[field] = 0.0

        return item

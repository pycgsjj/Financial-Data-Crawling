"""
AKShare 数据获取模块 - 替代已失效的新浪财经 API

通过 AKShare 获取 A 股财务报表和财务指标数据。
AKShare 底层封装了新浪/东方财富/同花顺等数据源。

安装: pip install akshare
参考: https://github.com/akfamily/akshare
"""

import os
import csv
import re
import logging
import time

logger = logging.getLogger(__name__)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(ROOT_DIR, 'output')


class AKShareDataFetcher:
    """使用 AKShare 获取 A 股财务数据"""

    # THS abstract column name mapping (Chinese -> English)
    _THS_MAP = {
        '净利润': 'net_profit',
        '净利润同比增长': 'net_profit_growth',
        '营业总收入': 'total_revenue',
        '营业总收入同比增长': 'revenue_growth',
        '基本每股收益': 'eps',
        '每股净资产': 'net_asset_per_share',
        '每股未分配利润': 'retained_earnings_per_share',
        '每股经营现金流': 'operating_cf_per_share',
        '销售净利率': 'net_profit_margin',
        '销售毛利率': 'gross_profit_margin',
        '净资产收益率': 'roe',
        '净资产收益率-摊薄': 'roe_diluted',
        '流动比率': 'current_ratio',
        '速动比率': 'quick_ratio',
        '资产负债率': 'debt_to_assets',
        '存货周转率': 'inventory_turnover',
        '权益乘数': 'equity_multiplier',
    }

    def __init__(self, delay=1.0):
        self._ak = None
        self.delay = delay

    @property
    def ak(self):
        if self._ak is None:
            try:
                import akshare as ak
                self._ak = ak
            except ImportError:
                raise ImportError("请先安装 akshare: pip install akshare")
        return self._ak

    def fetch_indicators_by_ths(self, stock_code):
        """使用同花顺数据源获取财务指标"""
        try:
            df = self.ak.stock_financial_abstract_ths(symbol=stock_code)
            if df is None or df.empty:
                logger.warning(f"{stock_code} - THS 无数据")
                return []

            raw_columns = df.columns.tolist()
            records = df.to_dict('records')

            result = []
            for record in records:
                row = {}
                for cn_col, value in record.items():
                    eng_col = self._THS_MAP.get(cn_col)
                    if eng_col:
                        row[eng_col] = value
                if row:
                    report_date = record.get(raw_columns[0], '')
                    if report_date:
                        row['report_date'] = str(report_date).strip()
                    result.append(row)

            return result
        except Exception as e:
            logger.warning(f"{stock_code} - THS 获取失败: {e}")
            return []

    def fetch_all_indicators(self, stock_codes, limit=None):
        """批量获取财务指标"""
        if limit:
            stock_codes = stock_codes[:limit]

        all_rows = []
        total = len(stock_codes)

        for i, code in enumerate(stock_codes):
            records = self.fetch_indicators_by_ths(code)
            for rec in records:
                row = {
                    'stock_code': code,
                    'stock_name': '',
                    'industry': '',
                    'report_date': rec.get('report_date', ''),
                    'fiscal_year': '',
                    'fiscal_quarter': '',
                    'roe': self._safe_float(rec.get('roe')),
                    'roa': '',
                    'gross_profit_margin': self._safe_float(rec.get('gross_profit_margin')),
                    'net_profit_margin': self._safe_float(rec.get('net_profit_margin')),
                    'current_ratio': self._safe_float(rec.get('current_ratio')),
                    'quick_ratio': self._safe_float(rec.get('quick_ratio')),
                    'debt_to_assets': self._safe_float(rec.get('debt_to_assets')),
                    'revenue_growth': self._parse_percent(rec.get('revenue_growth')),
                    'net_profit_growth': self._parse_percent(rec.get('net_profit_growth')),
                    'total_asset_growth': '',
                    'eps': self._safe_float(rec.get('eps')),
                    'net_asset_per_share': self._safe_float(rec.get('net_asset_per_share')),
                    'operating_cf_per_share': self._safe_float(rec.get('operating_cf_per_share')),
                    'inventory_turnover': self._safe_float(rec.get('inventory_turnover')),
                    'receivables_turnover': '',
                }
                year, quarter = self._parse_report_date(rec.get('report_date', ''))
                row['fiscal_year'] = year
                row['fiscal_quarter'] = quarter
                all_rows.append(row)

            if i < total - 1:
                time.sleep(self.delay)

            if (i + 1) % 50 == 0 or i == total - 1:
                logger.info(f"指标获取进度: {i+1}/{total}")

        return all_rows

    def save_indicators_csv(self, rows, filename='financial_indicators.csv'):
        """保存指标数据到 CSV"""
        if not rows:
            logger.warning("无指标数据可保存")
            return

        fields = ['stock_code', 'stock_name', 'industry', 'report_date',
                  'fiscal_year', 'fiscal_quarter',
                  'roe', 'roa', 'gross_profit_margin', 'net_profit_margin',
                  'current_ratio', 'quick_ratio', 'debt_to_assets',
                  'revenue_growth', 'net_profit_growth', 'total_asset_growth',
                  'eps', 'net_asset_per_share', 'operating_cf_per_share',
                  'inventory_turnover', 'receivables_turnover']

        filepath = os.path.join(OUTPUT_DIR, filename)
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

        logger.info(f"已保存 {len(rows)} 条指标数据至: {filepath}")

    def enrich_stock_industries(self, stock_list_path=None, stock_codes=None, max_stocks=None):
        """补充股票行业分类信息（使用东方财富接口）

        Args:
            stock_list_path: stock_list.csv 路径
            stock_codes: 仅补充指定股票代码的行业，为 None 则处理所有
            max_stocks: 最多处理的股票数
        """
        if stock_list_path is None:
            stock_list_path = os.path.join(OUTPUT_DIR, 'stock_list.csv')

        if not os.path.exists(stock_list_path):
            logger.warning(f"股票列表不存在: {stock_list_path}")
            return False

        with open(stock_list_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        if not rows:
            logger.warning("股票列表为空")
            return False

        fields = reader.fieldnames
        logger.info(f"开始补充 {len(rows)} 只股票的行业信息...")

        # 过滤：只处理指定股票代码，或全部
        if stock_codes:
            code_set = set(stock_codes)
            stocks_to_process = [r for r in rows if r.get('stock_code', '').strip() in code_set]
            logger.info(f"仅补充 {len(stocks_to_process)} 只指定股票的行业")
        else:
            stocks_to_process = rows

        stocks_to_process = stocks_to_process[:max_stocks] if max_stocks else stocks_to_process
        updated = 0
        skipped = 0

        for i, row in enumerate(stocks_to_process):
            if row.get('industry', '').strip():
                skipped += 1
                continue

            code = row.get('stock_code', '').strip()
            if not code:
                continue

            try:
                df = self.ak.stock_individual_info_em(symbol=code, timeout=10)
                if df is not None and not df.empty:
                    industry_row = df[df['item'] == '行业']
                    if not industry_row.empty:
                        industry_name = industry_row['value'].values[0]
                        row['industry'] = str(industry_name).strip()
                        updated += 1
            except Exception as e:
                logger.debug(f"{code} - 行业查询失败: {e}")

            if i < len(stocks_to_process) - 1:
                time.sleep(1.0)

            if (i + 1) % 50 == 0 or i == len(stocks_to_process) - 1:
                logger.info(f"行业补充进度: {i+1}/{len(stocks_to_process)} (已更新 {updated})")

        logger.info(f"行业补充完成: 更新 {updated} 只, 跳过 {skipped} 只")

        with open(stock_list_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

        logger.info(f"已更新: {stock_list_path}")
        return updated > 0

    def _get_prefix(self, stock_code):
        code = str(stock_code).zfill(6)
        if code.startswith('6'):
            return 'sh'
        elif code.startswith(('0', '3')):
            return 'sz'
        elif code.startswith(('4', '8')):
            return 'bj'
        return 'sh'

    @staticmethod
    def _safe_float(value):
        if value is None or value == '' or value is False:
            return ''
        try:
            val = str(value).replace('%', '').replace('％', '').replace(',', '').strip()
            if val in ('--', '-', ''):
                return ''
            return float(val)
        except (ValueError, TypeError):
            return ''

    @staticmethod
    def _parse_percent(value):
        if value is None or value is False or value == '':
            return ''
        try:
            val = str(value).replace('%', '').replace('％', '').replace(',', '').strip()
            if val in ('--', '-', ''):
                return ''
            return float(val)
        except (ValueError, TypeError):
            return ''

    @staticmethod
    def _parse_report_date(date_str):
        if not date_str:
            return ('', '')
        match = re.search(r'(\d{4})', str(date_str))
        year = int(match.group(1)) if match else ''
        match = re.search(r'-(\d{2})', str(date_str))
        if match:
            month = int(match.group(1))
            quarter = (month + 2) // 3
        else:
            quarter = '' if year == '' else 4
        return (year, quarter)


def main():
    """测试运行"""
    logging.basicConfig(level=logging.INFO)
    fetcher = AKShareDataFetcher(delay=1.0)

    records = fetcher.fetch_indicators_by_ths('600519')
    print(f"获取到 {len(records)} 条记录")
    if records:
        for k, v in records[0].items():
            print(f"{k}: {v}")


if __name__ == '__main__':
    main()

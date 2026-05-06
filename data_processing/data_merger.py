"""
数据合并模块 - 将爬取的原始CSV数据合并为Power BI可直接使用的宽表
输出: financial_analysis_wide.csv (单宽表) + 各维度表
"""

import os
import csv
import logging
from collections import defaultdict

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 项目根目录
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(ROOT_DIR, 'output')


def ensure_output_dir():
    """确保输出目录存在"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)


def load_csv(filename):
    """从output目录加载CSV文件"""
    filepath = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        logger.warning(f"文件不存在: {filepath}")
        return []
    with open(filepath, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        return list(reader)


class DataMerger:
    """数据合并器：将多源CSV合并为Power BI宽表"""

    def __init__(self):
        ensure_output_dir()
        self.stock_data = {}
        self.indicator_data = defaultdict(list)
        self.report_data = defaultdict(list)

    def load_all(self):
        """加载所有数据源"""
        # 加载股票列表
        stocks = load_csv('stock_list.csv')
        for s in stocks:
            code = s.get('stock_code', '').strip()
            if code:
                self.stock_data[code] = s

        # 加载财务指标
        indicators = load_csv('financial_indicators.csv')
        for ind in indicators:
            code = ind.get('stock_code', '').strip()
            if code:
                self.indicator_data[code].append(ind)

        # 加载财务报表
        reports = load_csv('financial_reports.csv')
        for rep in reports:
            code = rep.get('stock_code', '').strip()
            if code:
                self.report_data[code].append(rep)

        logger.info(f"加载股票: {len(self.stock_data)}只")
        logger.info(f"加载指标: {sum(len(v) for v in self.indicator_data.values())}条")
        logger.info(f"加载报表: {sum(len(v) for v in self.report_data.values())}条")

    def build_wide_table(self):
        """构建Power BI宽表（每条记录=一个股票+报告期）"""
        wide_rows = []

        for code, indicators in self.indicator_data.items():
            stock_info = self.stock_data.get(code, {})
            for ind in indicators:
                row = {
                    'stock_code': code,
                    'stock_name': stock_info.get('stock_name', ind.get('stock_name', '')),
                    'industry': stock_info.get('industry', ind.get('industry', '')),
                    'exchange': stock_info.get('exchange', ''),
                    'report_date': ind.get('report_date', ''),
                    'fiscal_year': ind.get('fiscal_year', ''),
                    'fiscal_quarter': ind.get('fiscal_quarter', ''),
                    # 盈利能力
                    'roe': self._safe_float(ind.get('roe')),
                    'roa': self._safe_float(ind.get('roa')),
                    'gross_profit_margin': self._safe_float(ind.get('gross_profit_margin')),
                    'net_profit_margin': self._safe_float(ind.get('net_profit_margin')),
                    # 偿债能力
                    'current_ratio': self._safe_float(ind.get('current_ratio')),
                    'quick_ratio': self._safe_float(ind.get('quick_ratio')),
                    'debt_to_assets': self._safe_float(ind.get('debt_to_assets')),
                    # 成长能力
                    'revenue_growth': self._safe_float(ind.get('revenue_growth')),
                    'net_profit_growth': self._safe_float(ind.get('net_profit_growth')),
                    'total_asset_growth': self._safe_float(ind.get('total_asset_growth')),
                    # 每股指标
                    'eps': self._safe_float(ind.get('eps')),
                    'net_asset_per_share': self._safe_float(ind.get('net_asset_per_share')),
                    'operating_cf_per_share': self._safe_float(ind.get('operating_cf_per_share')),
                    # 运营能力
                    'inventory_turnover': self._safe_float(ind.get('inventory_turnover')),
                    'receivables_turnover': self._safe_float(ind.get('receivables_turnover')),
                }
                wide_rows.append(row)

        logger.info(f"宽表共 {len(wide_rows)} 条记录")
        return wide_rows

    def build_industry_summary(self, wide_rows):
        """构建行业汇总表（行业对标基准数据）"""
        # 按行业+报告期分组
        groups = defaultdict(list)
        for row in wide_rows:
            key = (row['industry'], row['report_date'])
            groups[key].append(row)

        summary_rows = []
        for (industry, report_date), rows in groups.items():
            if not industry:
                continue
            summary = {
                'industry': industry,
                'report_date': report_date,
                'company_count': len(rows),
            }

            # 计算各指标的中位数和平均值
            metrics = [
                'roe', 'roa', 'gross_profit_margin', 'net_profit_margin',
                'current_ratio', 'quick_ratio', 'debt_to_assets',
                'revenue_growth', 'net_profit_growth', 'total_asset_growth',
                'eps', 'net_asset_per_share', 'operating_cf_per_share',
                'inventory_turnover', 'receivables_turnover',
            ]
            for metric in metrics:
                values = [r[metric] for r in rows if r[metric] is not None]
                if values:
                    summary[f'{metric}_avg'] = sum(values) / len(values)
                    summary[f'{metric}_median'] = sorted(values)[len(values) // 2]
                    summary[f'{metric}_max'] = max(values)
                    summary[f'{metric}_min'] = min(values)
                    # 百分位排名
                    summary[f'{metric}_p25'] = sorted(values)[int(len(values) * 0.25)]
                    summary[f'{metric}_p75'] = sorted(values)[int(len(values) * 0.75)]
                else:
                    summary[f'{metric}_avg'] = None
                    summary[f'{metric}_median'] = None
                    summary[f'{metric}_max'] = None
                    summary[f'{metric}_min'] = None

            summary_rows.append(summary)

        logger.info(f"行业汇总表: {len(summary_rows)} 条行业-报告期记录")
        return summary_rows

    def build_individual_vs_industry(self, wide_rows, industry_summary):
        """构建个体vs行业对标表"""
        # 将行业汇总转为字典 for easy lookup
        industry_lookup = {}
        for s in industry_summary:
            key = (s['industry'], s['report_date'])
            industry_lookup[key] = s

        comparison_rows = []
        for row in wide_rows:
            key = (row['industry'], row['report_date'])
            bench = industry_lookup.get(key)
            if not bench:
                continue

            comparison = dict(row)  # 复制所有字段
            comparison['industry_company_count'] = bench['company_count']

            for metric in ['roe', 'roa', 'gross_profit_margin', 'net_profit_margin',
                           'current_ratio', 'debt_to_assets', 'revenue_growth']:
                avg_key = f'{metric}_avg'
                median_key = f'{metric}_median'
                comparison[f'{metric}_industry_avg'] = bench.get(avg_key)
                comparison[f'{metric}_industry_median'] = bench.get(median_key)
                # 差值
                if row.get(metric) is not None and bench.get(avg_key) is not None:
                    comparison[f'{metric}_vs_industry'] = row[metric] - bench[avg_key]
                else:
                    comparison[f'{metric}_vs_industry'] = None

            comparison_rows.append(comparison)

        logger.info(f"对标分析表: {len(comparison_rows)} 条记录")
        return comparison_rows

    def save_csv(self, rows, filename):
        """保存数据到CSV"""
        if not rows:
            logger.warning(f"无数据可保存: {filename}")
            return
        filepath = os.path.join(OUTPUT_DIR, filename)
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        logger.info(f"已保存: {filepath} ({len(rows)}条)")

    def run(self):
        """执行完整的数据合并与对标计算流程"""
        logger.info("=" * 50)
        logger.info("开始数据合并与对标分析")
        logger.info("=" * 50)

        self.load_all()

        # 1. 构建宽表
        wide_rows = self.build_wide_table()
        self.save_csv(wide_rows, 'financial_analysis_wide.csv')

        # 2. 构建行业汇总
        industry_summary = self.build_industry_summary(wide_rows)
        self.save_csv(industry_summary, 'industry_benchmarks.csv')

        # 3. 构建个体vs行业对标
        comparison_rows = self.build_individual_vs_industry(wide_rows, industry_summary)
        self.save_csv(comparison_rows, 'individual_vs_industry.csv')

        logger.info("数据合并与对标分析完成!")
        return wide_rows, industry_summary, comparison_rows

    @staticmethod
    def _safe_float(value):
        """安全转换为float"""
        if value is None or value == '':
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None


def main():
    merger = DataMerger()
    merger.run()


if __name__ == '__main__':
    main()

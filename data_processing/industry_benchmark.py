"""
行业对标分析模块 - 计算行业基准、百分位排名、Z-score等分析指标
用于生成更丰富的Power BI对标数据
"""

import os
import csv
import json
import logging
from collections import defaultdict

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(ROOT_DIR, 'output')
CONFIG_DIR = os.path.join(ROOT_DIR, 'config')


class IndustryBenchmarkAnalyzer:
    """行业对标分析器"""

    # 行业分类 (证监会一级行业)
    INDUSTRY_CATEGORIES = {
        'A': '农、林、牧、渔业',
        'B': '采矿业',
        'C': '制造业',
        'D': '电力、热力、燃气及水生产和供应业',
        'E': '建筑业',
        'F': '批发和零售业',
        'G': '交通运输、仓储和邮政业',
        'H': '住宿和餐饮业',
        'I': '信息传输、软件和信息技术服务业',
        'J': '金融业',
        'K': '房地产业',
        'L': '租赁和商务服务业',
        'M': '科学研究和技术服务业',
        'N': '水利、环境和公共设施管理业',
        'O': '居民服务、修理和其他服务业',
        'P': '教育',
        'Q': '卫生和社会工作',
        'R': '文化、体育和娱乐业',
        'S': '综合',
    }

    def __init__(self):
        self.data = []

    def load_data(self, filename='financial_analysis_wide.csv'):
        """加载宽表数据"""
        filepath = os.path.join(OUTPUT_DIR, filename)
        if not os.path.exists(filepath):
            logger.warning(f"宽表文件不存在: {filepath}")
            return False

        with open(filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            self.data = list(reader)

        logger.info(f"加载宽表数据: {len(self.data)}条")
        return len(self.data) > 0

    def percentile_rank(self, values, value):
        """计算百分位排名"""
        if not values or value is None:
            return None
        count_less = sum(1 for v in values if v is not None and v < value)
        count_equal = sum(1 for v in values if v is not None and v == value)
        return (count_less + 0.5 * count_equal) / len(values) * 100

    def calculate_z_score(self, values, value):
        """计算Z-score（标准分数）"""
        if not values or value is None:
            return None
        valid = [v for v in values if v is not None]
        if len(valid) < 2:
            return None
        mean = sum(valid) / len(valid)
        variance = sum((x - mean) ** 2 for x in valid) / (len(valid) - 1)
        std = variance ** 0.5
        if std == 0:
            return 0
        return (value - mean) / std

    def calculate_industry_ranking(self, metric='roe'):
        """计算行业内各公司的百分位排名和Z-score"""
        if not self.data:
            logger.warning("无数据，请先加载数据")
            return []

        # 按行业+报告期分组
        groups = defaultdict(list)
        for row in self.data:
            industry = row.get('industry', '')
            report_date = row.get('report_date', '')
            if industry and report_date:
                groups[(industry, report_date)].append(row)

        ranking_rows = []
        for (industry, report_date), rows in groups.items():
            # 收集指标值
            values = []
            for row in rows:
                try:
                    val = float(row.get(metric, 0) or 0)
                    values.append(val)
                except (ValueError, TypeError):
                    values.append(None)

            # 计算排名
            for i, row in enumerate(rows):
                val = values[i]
                if val is not None:
                    percentile = self.percentile_rank(
                        [v for v in values if v is not None], val)
                    z_score = self.calculate_z_score(
                        [v for v in values if v is not None], val)
                else:
                    percentile = None
                    z_score = None

                ranking_rows.append({
                    'stock_code': row.get('stock_code', ''),
                    'stock_name': row.get('stock_name', ''),
                    'industry': industry,
                    'report_date': report_date,
                    f'{metric}_value': val,
                    f'{metric}_percentile': percentile,
                    f'{metric}_z_score': z_score,
                    f'{metric}_rating': self._rating_label(percentile),
                })

        return ranking_rows

    def _rating_label(self, percentile):
        """根据百分位给出评级标签"""
        if percentile is None:
            return 'N/A'
        if percentile >= 90:
            return '优秀'
        elif percentile >= 75:
            return '良好'
        elif percentile >= 50:
            return '中等'
        elif percentile >= 25:
            return '较弱'
        else:
            return '差'

    def build_radar_chart_data(self, industry, report_date):
        """构建雷达图数据（用于Power BI蜘蛛图）"""
        if not self.data:
            return None

        # 筛选该行业该报告期的数据
        industry_data = [
            r for r in self.data
            if r.get('industry') == industry and r.get('report_date') == report_date
        ]
        if not industry_data:
            return None

        # 计算行业均值
        metrics = ['roe', 'roa', 'gross_profit_margin', 'net_profit_margin',
                   'current_ratio', 'revenue_growth']

        industry_avg = {}
        for metric in metrics:
            values = []
            for row in industry_data:
                try:
                    val = float(row.get(metric, 0) or 0)
                    values.append(val)
                except (ValueError, TypeError):
                    pass
            industry_avg[metric] = sum(values) / len(values) if values else 0

        # 公司数据（相对行业均值的归一化分数）
        company_radar = []
        for row in industry_data:
            stock_code = row.get('stock_code', '')
            stock_name = row.get('stock_name', '')
            scores = {}
            for metric in metrics:
                try:
                    val = float(row.get(metric, 0) or 0)
                    avg = industry_avg[metric]
                    if avg != 0:
                        scores[metric] = round(val / avg * 100, 1)
                    else:
                        scores[metric] = 0
                except (ValueError, TypeError):
                    scores[metric] = 0
            company_radar.append({
                'stock_code': stock_code,
                'stock_name': stock_name,
                **scores
            })

        return {
            'industry': industry,
            'report_date': report_date,
            'industry_avg': industry_avg,
            'companies': company_radar,
        }

    def save_all_rankings(self):
        """计算并保存所有常用指标的排名数据"""
        metrics = ['roe', 'roa', 'debt_to_assets', 'current_ratio',
                   'revenue_growth', 'net_profit_margin', 'gross_profit_margin']
        for metric in metrics:
            try:
                rankings = self.calculate_industry_ranking(metric)
                if rankings:
                    filename = f'ranking_{metric}.csv'
                    filepath = os.path.join(OUTPUT_DIR, filename)
                    with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                        writer = csv.DictWriter(f, fieldnames=rankings[0].keys())
                        writer.writeheader()
                        writer.writerows(rankings)
                    logger.info(f"已保存: {filename}")
            except Exception as e:
                logger.error(f"计算 {metric} 排名失败: {e}")

    def run(self):
        """执行完整对标分析"""
        if not self.load_data():
            return False

        logger.info("开始行业对标分析...")
        self.save_all_rankings()
        logger.info("行业对标分析完成!")
        return True


def main():
    analyzer = IndustryBenchmarkAnalyzer()
    analyzer.run()


if __name__ == '__main__':
    main()

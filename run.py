#!/usr/bin/env python3
"""
上市公司财务数据爬取与对标分析 - 主入口脚本

一键运行：爬取数据 -> 清洗处理 -> 对标分析 -> 输出CSV

Usage:
    python run.py                    # 运行完整流程（默认仅爬取沪深主板）
    python run.py --mode all         # 完整流程：爬取全部A股+分析
    python run.py --mode crawl       # 仅爬取数据
    python run.py --mode process     # 仅数据处理（需先爬取）
    python run.py --stock-codes 600000,600519,000858  # 指定股票
    python run.py --report-types balance_sheet,income_statement  # 指定报表类型
    python run.py --max-stocks 100   # 限制爬取数量（测试用）
    python run.py --skip-indicators  # 跳过财务指标爬取（仅爬报表）
"""

import os
import sys
import argparse
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('run')


def setup_environment():
    """设置环境变量和路径"""
    project_root = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, project_root)
    os.environ['SCRAPY_SETTINGS_MODULE'] = 'financial_analysis.settings'
    return project_root


def ensure_output_dir():
    """确保输出目录存在"""
    output_dir = os.path.join(setup_environment(), 'output')
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def run_spiders_sequentially(spider_configs):
    """使用 CrawlerRunner 依次运行多个爬虫（避免 ReactorNotRestartable）

    Args:
        spider_configs: list of (spider_name, settings_overrides, spider_kwargs)
                       settings_overrides: dict of Scrapy settings to override, or None
                       spider_kwargs: dict of kwargs to pass to spider __init__, or None
    """
    from twisted.internet import reactor, defer
    from scrapy.crawler import CrawlerRunner
    from scrapy.utils.project import get_project_settings

    @defer.inlineCallbacks
    def crawl():
        for spider_name, settings_overrides, spider_kwargs in spider_configs:
            logger.info(f"开始运行爬虫: {spider_name}")
            settings = get_project_settings()
            if settings_overrides:
                settings.update(settings_overrides)
            runner = CrawlerRunner(settings)
            kwargs = spider_kwargs or {}
            yield runner.crawl(spider_name, **kwargs)
            logger.info(f"爬虫完成: {spider_name}")
        reactor.stop()

    crawl()
    reactor.run()


def run_data_processing():
    """运行数据后处理"""
    project_root = setup_environment()
    logger.info("=" * 50)
    logger.info("开始数据合并与对标分析")
    logger.info("=" * 50)

    try:
        sys.path.insert(0, project_root)
        from data_processing.data_merger import DataMerger
        merger = DataMerger()
        merger.run()

        from data_processing.industry_benchmark import IndustryBenchmarkAnalyzer
        analyzer = IndustryBenchmarkAnalyzer()
        analyzer.run()
    except Exception as e:
        logger.error(f"数据处理失败: {e}")
        raise


def main():
    parser = argparse.ArgumentParser(
        description='上市公司财务数据爬取与对标分析系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py                           # 默认：爬取+分析
  python run.py --mode crawl              # 仅爬取
  python run.py --mode process            # 仅处理（需先有爬取数据）
  python run.py --stock-codes 600519,000858  # 指定股票
  python run.py --max-stocks 50           # 限制前50只
        """
    )
    parser.add_argument('--mode', choices=['all', 'crawl', 'process'],
                        default='all', help='运行模式')
    parser.add_argument('--stock-codes', type=str,
                        help='指定股票代码(逗号分隔), 为空时爬取全部A股')
    parser.add_argument('--max-stocks', type=int, default=0,
                        help='最大爬取数量(测试用, 0=不限)')
    parser.add_argument('--report-types', type=str, default='',
                        help='报表类型(逗号分隔): balance_sheet,income_statement,cash_flow')
    parser.add_argument('--skip-stock-list', action='store_true',
                        help='跳过股票列表爬取（使用已有列表）')
    parser.add_argument('--skip-indicators', action='store_true',
                        help='跳过财务指标爬取')
    parser.add_argument('--delay', type=float, default=1.5,
                        help='下载延迟秒数(默认1.5)')
    parser.add_argument('--enrich-industry', action='store_true',
                        help='补充行业分类信息（需调用东方财富接口，耗时较长）')

    args = parser.parse_args()
    project_root = setup_environment()
    output_dir = ensure_output_dir()

    start_time = datetime.now()
    logger.info(f"===== 上市公司财务数据爬取与对标分析 =====")
    logger.info(f"运行模式: {args.mode}")
    logger.info(f"时间: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"输出目录: {output_dir}")

    if args.mode in ('all', 'crawl'):
        # Step 1: 股票列表（Scrapy 爬虫可用）
        stock_codes = []
        if not args.skip_stock_list:
            run_spiders_sequentially([
                ('stock_list',
                 {'DOWNLOAD_DELAY': min(args.delay, 1.0), 'CONCURRENT_REQUESTS': 1},
                 None)
            ])

        # 获取待爬取的股票代码列表
        if args.stock_codes:
            stock_codes = [c.strip() for c in args.stock_codes.split(',')]
        elif args.max_stocks > 0:
            stock_codes = _load_top_stocks(args.max_stocks)

        # Step 2: 财务报表和指标（新浪 API 已失效，改用 AKShare）
        if not stock_codes:
            stock_codes = _load_all_stock_codes()

        if stock_codes:
            logger.info(f"使用 AKShare 获取 {len(stock_codes)} 只股票的财务数据")
            from data_processing.akshare_utils import AKShareDataFetcher
            fetcher = AKShareDataFetcher(delay=args.delay)

            if not args.skip_indicators:
                indicators = fetcher.fetch_all_indicators(stock_codes)
                fetcher.save_indicators_csv(indicators)
            else:
                logger.info("已跳过财务指标获取")

            logger.info("AKShare 数据获取完成!")

            if args.enrich_industry:
                logger.info("开始补充行业分类信息...")
                fetcher.enrich_stock_industries(
                    stock_codes=stock_codes if stock_codes else None,
                    max_stocks=args.max_stocks if args.max_stocks > 0 else None
                )
        else:
            logger.warning("未找到股票代码，跳过财务数据获取")

        logger.info("爬取阶段完成!")

    if args.mode in ('all', 'process'):
        run_data_processing()

    elapsed = (datetime.now() - start_time).total_seconds()
    logger.info(f"===== 全部完成! 耗时: {elapsed:.1f}秒 =====")
    logger.info(f"输出文件位于: {output_dir}")
    logger.info("文件清单:")
    for f in sorted(os.listdir(output_dir)):
        fpath = os.path.join(output_dir, f)
        if os.path.isfile(fpath):
            size = os.path.getsize(fpath)
            logger.info(f"  - {f} ({size/1024:.1f} KB)")


def _load_all_stock_codes():
    """从 stock_list.csv 读取所有股票代码"""
    import csv
    output_dir = os.path.join(setup_environment(), 'output')
    fpath = os.path.join(output_dir, 'stock_list.csv')
    if not os.path.exists(fpath):
        logger.warning(f"股票列表文件不存在: {fpath}")
        return []
    codes = []
    with open(fpath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            code = row.get('stock_code', '').strip()
            if code:
                codes.append(code)
    logger.info(f"从 stock_list.csv 加载了 {len(codes)} 只股票")
    return codes


def _load_top_stocks(n):
    """加载前N只股票（用于测试）"""
    import csv
    output_dir = os.path.join(setup_environment(), 'output')
    fpath = os.path.join(output_dir, 'stock_list.csv')
    if not os.path.exists(fpath):
        logger.warning(f"股票列表文件不存在: {fpath}")
        return []
    codes = []
    with open(fpath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i >= n:
                break
            code = row.get('stock_code', '').strip()
            if code:
                codes.append(code)
    logger.info(f"加载前{n}只股票: {codes[:5]}...")
    return codes


if __name__ == '__main__':
    main()

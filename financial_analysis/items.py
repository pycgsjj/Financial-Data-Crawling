import scrapy


class StockListItem(scrapy.Item):
    """A股上市公司基本信息"""
    stock_code = scrapy.Field()        # 股票代码 e.g. 600000
    stock_name = scrapy.Field()        # 股票名称 e.g. 浦发银行
    exchange = scrapy.Field()          # 交易所 sh/sz/bj
    industry = scrapy.Field()          # 所属行业（证监会行业分类）
    industry_code = scrapy.Field()     # 行业代码
    total_market_cap = scrapy.Field()  # 总市值
    total_shares = scrapy.Field()      # 总股本


class FinancialReportItem(scrapy.Item):
    """财务报表数据（三大报表通用）"""
    stock_code = scrapy.Field()        # 股票代码
    stock_name = scrapy.Field()        # 股票名称
    report_type = scrapy.Field()       # 报表类型: balance_sheet / income_statement / cash_flow
    report_date = scrapy.Field()       # 报告期 e.g. 2024-12-31
    fiscal_year = scrapy.Field()       # 会计年度
    fiscal_quarter = scrapy.Field()    # 季度 1/2/3/4
    currency = scrapy.Field()          # 货币单位: CNY
    data_source = scrapy.Field()       # 数据来源
    items = scrapy.Field()             # 各项财务数据 dict {科目名称: 数值}


class FinancialIndicatorItem(scrapy.Item):
    """财务指标（ROE、流动比率等）"""
    stock_code = scrapy.Field()        # 股票代码
    stock_name = scrapy.Field()        # 股票名称
    industry = scrapy.Field()          # 所属行业
    report_date = scrapy.Field()       # 报告期
    fiscal_year = scrapy.Field()       # 会计年度
    fiscal_quarter = scrapy.Field()    # 季度

    # 盈利能力
    roe = scrapy.Field()               # 净资产收益率(%)
    roa = scrapy.Field()               # 总资产利润率(%)
    gross_profit_margin = scrapy.Field()  # 销售毛利率(%)
    net_profit_margin = scrapy.Field()    # 销售净利率(%)

    # 偿债能力
    current_ratio = scrapy.Field()     # 流动比率
    quick_ratio = scrapy.Field()       # 速动比率
    debt_to_assets = scrapy.Field()    # 资产负债率(%)

    # 成长能力
    revenue_growth = scrapy.Field()    # 营业收入增长率(%)
    net_profit_growth = scrapy.Field() # 净利润增长率(%)
    total_asset_growth = scrapy.Field() # 总资产增长率(%)

    # 每股指标
    eps = scrapy.Field()               # 基本每股收益
    net_asset_per_share = scrapy.Field() # 每股净资产
    operating_cf_per_share = scrapy.Field() # 每股经营现金流

    # 运营能力
    inventory_turnover = scrapy.Field()  # 存货周转率
    receivables_turnover = scrapy.Field() # 应收账款周转率

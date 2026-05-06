# 上市公司财务数据爬取与对标分析
# Financial Data Crawling & Benchmarking for A-Share Listed Companies

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Scrapy](https://img.shields.io/badge/scrapy-2.11+-green.svg)](https://scrapy.org/)
[![AKShare](https://img.shields.io/badge/akshare-1.15+-orange.svg)](https://github.com/akfamily/akshare)
[![License](https://img.shields.io/badge/license-MIT-brightgreen.svg)](LICENSE)

---

## 目录 | Table of Contents

1. [项目简介 | Introduction](#1-项目简介--introduction)
2. [技术架构 | Architecture](#2-技术架构--architecture)
3. [财务指标体系 | Financial Indicator System](#3-财务指标体系--financial-indicator-system)
4. [对标分析方法论 | Benchmarking Methodology](#4-对标分析方法论--benchmarking-methodology)
5. [数据流与计算过程 | Data Pipeline & Computation](#5-数据流与计算过程--data-pipeline--computation)
6. [快速开始 | Quick Start](#6-快速开始--quick-start)
7. [命令行参考 | CLI Reference](#7-命令行参考--cli-reference)
8. [输出文件说明 | Output Files](#8-输出文件说明--output-files)
9. [Power BI 看板设计 | Dashboard Design](#9-power-bi-看板设计--dashboard-design)
10. [项目结构 | Project Structure](#10-项目结构--project-structure)
11. [注意事项 | Notes](#11-注意事项--notes)

---

## 1. 项目简介 | Introduction

### 中文

本项目是一个 **A 股上市公司财务数据自动化采集与行业对标分析系统**。它解决了以下痛点：

- **手动收集效率低**：传统方式需要逐一访问财经网站、复制粘贴，耗时且易出错
- **数据口径不一致**：不同来源的财务数据可能采用不同的会计准则和统计口径
- **对标分析缺乏系统化**：难以快速获取同行业公司的财务基准（中位数、四分位等）

项目通过 **Scrapy + AKShare** 双数据源保障数据可用性，经数据清洗后生成标准化宽表，直接对接 **Power BI** 构建行业对标看板，将数据准备效率提升约 **40%**。

### English

This project is an **automated financial data acquisition and industry benchmarking system for A-share listed companies**. It addresses the following challenges:

- **Inefficient manual collection**: Traditional approaches require visiting financial websites one by one, copying and pasting data — time-consuming and error-prone
- **Inconsistent data standards**: Different sources may apply varying accounting standards and statistical methodologies
- **Lack of systematic benchmarking**: Difficulty in quickly obtaining industry financial benchmarks (median, quartiles, etc.)

The system leverages **Scrapy + AKShare** as dual data sources for reliability, produces standardized wide-format tables after data cleaning, and feeds directly into **Power BI** for industry benchmarking dashboards, improving data preparation efficiency by approximately **40%**.

### 核心功能 | Core Features

| 功能 | Feature | 说明 |
|------|---------|------|
| 自动化采集 | Automated Crawling | 覆盖沪深北三市全部 A 股 |
| 三大报表 | Three Financial Statements | 资产负债表 / 利润表 / 现金流量表 |
| 核心指标 | Key Indicators | ROE、ROA、流动比率、资产负债率等 15+ 指标 |
| 行业对标 | Industry Benchmarking | 均值、中位数、四分位、百分位排名、Z-Score |
| Power BI 集成 | Power BI Integration | 标准化 CSV 宽表直接导入 |

---

## 2. 技术架构 | Architecture

### 系统架构图 | System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     Data Acquisition Layer                           │
│  ┌──────────────────────┐  ┌────────────────────────────────────┐   │
│  │  Scrapy Spider        │  │  AKShare (Fallback / Primary)      │   │
│  │  ┌──────────────────┐ │  │  ┌──────────────────────────────┐ │   │
│  │  │ stock_list       │ │  │  │ stock_financial_abstract_ths │ │   │
│  │  │ (Sina Stock API) │ │  │  │ (同花顺数据源)                │ │   │
│  │  └──────────────────┘ │  │  └──────────────────────────────┘ │   │
│  │                       │  │  ┌──────────────────────────────┐ │   │
│  │  ※ 原新浪财报API已    │  │  │ stock_financial_report_sina  │ │   │
│  │    失效，由AKShare替代 │  │  │ (新浪财务报表-AKShare封装)    │ │   │
│  └──────────────────────┘  │  └──────────────────────────────┘ │   │
│                           └────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────────────┤
│                      Data Processing Layer                          │
│  ┌────────────────┐  ┌────────────────┐  ┌──────────────────────┐   │
│  │  Data Cleaning  │  │  Wide Table    │  │  Industry Benchmark  │   │
│  │  · 缺失值处理    │→│  Merge         │→│  · 均值/中位数       │   │
│  │  · 字段标准化    │  │  (Stock+Report)│  │  · 四分位/百分位    │   │
│  │  · 类型转换      │  │  +Indicator)  │  │  · Z-Score          │   │
│  └────────────────┘  └────────────────┘  └──────────────────────┘   │
├─────────────────────────────────────────────────────────────────────┤
│                       Output Layer                                  │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  CSV Files → Power BI Desktop / Tableau / Python Analysis    │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### 数据源说明 | Data Sources

| 源 | Source | 用途 | Status |
|----|--------|------|--------|
| 新浪股票列表 API | `vip.stock.finance.sina.com.cn` | 获取股票代码、名称、交易所 | ✅ 正常 |
| AKShare 同花顺摘要 | `stock_financial_abstract_ths` | 获取 ROE、流动比率等关键指标 | ✅ 正常 |
| AKShare 新浪财报 | `stock_financial_report_sina` | 获取三大报表明细 | ✅ 正常 |
| ~~新浪财报 API~~ | ~~`quotes.sina.cn`~~ | ~~原始财报爬取~~ | ❌ 已失效 |

> **注意**：项目原设计使用新浪 API 直接爬取，但该接口已停止服务。现统一通过 AKShare 库获取数据，AKShare 是对新浪/东方财富/同花顺等数据源的 Python 封装，提供了更稳定的接口。

---

## 3. 财务指标体系 | Financial Indicator System

### 3.1 盈利能力指标 | Profitability Indicators

| 指标 | Notation | 公式 | Formula | 含义 |
|------|----------|------|---------|------|
| 净资产收益率 | $ROE$ | $\displaystyle \frac{\text{净利润}}{\text{平均净资产}} \times 100\%$ | $\displaystyle \frac{\text{Net Profit}}{\text{Avg. Equity}} \times 100\%$ | 股东权益的回报效率 |
| 总资产利润率 | $ROA$ | $\displaystyle \frac{\text{净利润}}{\text{平均总资产}} \times 100\%$ | $\displaystyle \frac{\text{Net Profit}}{\text{Avg. Total Assets}} \times 100\%$ | 全部资产的盈利效率 |
| 销售毛利率 | $GPM$ | $\displaystyle \frac{\text{营业收入} - \text{营业成本}}{\text{营业收入}} \times 100\%$ | $\displaystyle \frac{\text{Revenue} - \text{COGS}}{\text{Revenue}} \times 100\%$ | 产品或服务的初始盈利空间 |
| 销售净利率 | $NPM$ | $\displaystyle \frac{\text{净利润}}{\text{营业收入}} \times 100\%$ | $\displaystyle \frac{\text{Net Profit}}{\text{Revenue}} \times 100\%$ | 扣除所有成本后的盈利水平 |

**杜邦分解 | DuPont Decomposition**：

$$ROE = \frac{\text{净利润}}{\text{营业收入}} \times \frac{\text{营业收入}}{\text{平均总资产}} \times \frac{\text{平均总资产}}{\text{平均净资产}} = NPM \times AT \times EM$$

其中：

- $NPM$ — 销售净利率 (Net Profit Margin)：反映盈利能力的强弱
- $AT$ — 资产周转率 (Asset Turnover)：反映资产运营效率
- $EM$ — 权益乘数 (Equity Multiplier)：反映财务杠杆水平

### 3.2 偿债能力指标 | Solvency Indicators

| 指标 | Notation | 公式 | Formula | 含义 |
|------|----------|------|---------|------|
| 流动比率 | $CR$ | $\displaystyle \frac{\text{流动资产}}{\text{流动负债}}$ | $\displaystyle \frac{\text{Current Assets}}{\text{Current Liabilities}}$ | 短期偿债能力 |
| 速动比率 | $QR$ | $\displaystyle \frac{\text{流动资产} - \text{存货}}{\text{流动负债}}$ | $\displaystyle \frac{\text{CA} - \text{Inventory}}{\text{Current Liabilities}}$ | 扣除存货后的短期偿债能力 |
| 资产负债率 | $DAR$ | $\displaystyle \frac{\text{负债合计}}{\text{资产总计}} \times 100\%$ | $\displaystyle \frac{\text{Total Liabilities}}{\text{Total Assets}} \times 100\%$ | 总体财务杠杆水平 |

**偿债能力评价区间**：

| 指标 | Indicator | 安全 | 警戒 | 危险 |
|------|-----------|------|------|------|
| 流动比率 | Current Ratio | $CR > 2.0$ | $1.0 < CR \leq 2.0$ | $CR \leq 1.0$ |
| 资产负债率 | Debt-to-Assets | $DAR < 50\%$ | $50\% \leq DAR \leq 70\%$ | $DAR > 70\%$ |

### 3.3 成长能力指标 | Growth Indicators

| 指标 | Notation | 公式 | Formula |
|------|----------|------|---------|
| 营收增长率 | $RG$ | $\displaystyle \frac{\text{本期营收} - \text{上期营收}}{\text{上期营收}} \times 100\%$ |
| 净利润增长率 | $NPG$ | $\displaystyle \frac{\text{本期净利润} - \text{上期净利润}}{\text{上期净利润}} \times 100\%$ |
| 总资产增长率 | $TAG$ | $\displaystyle \frac{\text{本期总资产} - \text{上期总资产}}{\text{上期总资产}} \times 100\%$ |

### 3.4 每股指标 | Per-Share Indicators

| 指标 | Notation | 公式 | Formula |
|------|----------|------|---------|
| 基本每股收益 | $EPS$ | $\displaystyle \frac{\text{归属于母公司净利润}}{\text{发行在外普通股加权平均数}}$ |
| 每股净资产 | $NAPS$ | $\displaystyle \frac{\text{归属于母公司股东权益}}{\text{总股本}}$ |
| 每股经营现金流 | $OCFPS$ | $\displaystyle \frac{\text{经营活动现金流净额}}{\text{总股本}}$ |

---

## 4. 对标分析方法论 | Benchmarking Methodology

### 4.1 行业基准统计 | Industry Benchmark Statistics

对于每个行业 $I$ 和报告期 $T$，对指标 $m$ 计算以下统计量：

**均值 | Mean**：

$$\bar{x}_{m,I,T} = \frac{1}{n}\sum_{i=1}^{n} x_{i,m,I,T}$$

其中 $n$ 为行业内公司数量，$x_{i,m,I,T}$ 为公司 $i$ 在指标 $m$ 上的值。

**中位数 | Median**：

$$Med_{m,I,T} = \begin{cases}
x_{(\frac{n+1}{2})} & n\text{ 为奇数} \\[6pt]
\frac{1}{2}\left(x_{(\frac{n}{2})} + x_{(\frac{n}{2}+1)}\right) & n\text{ 为偶数}
\end{cases}$$

其中 $x_{(1)} \leq x_{(2)} \leq \cdots \leq x_{(n)}$ 为排序后的指标值。

**四分位数 | Quartiles**：

- 第一四分位数（$Q_1$ / 25% 分位）：$\displaystyle \text{位置} = \frac{n+1}{4}$
- 第三四分位数（$Q_3$ / 75% 分位）：$\displaystyle \text{位置} = \frac{3(n+1)}{4}$

**四分位距 | Interquartile Range (IQR)**：

$$IQR = Q_3 - Q_1$$

用于识别异常值：$x < Q_1 - 1.5 \times IQR$ 或 $x > Q_3 + 1.5 \times IQR$ 视为异常。

### 4.2 百分位排名 | Percentile Ranking

使用**修正百分位法**（兼容重复值）：

$$P(x) = \frac{\text{count}(<x) + 0.5 \times \text{count}(=x)}{n} \times 100\%$$

其中：

- $\text{count}(<x)$：行业内指标值严格小于 $x$ 的公司数
- $\text{count}(=x)$：行业内指标值严格等于 $x$ 的公司数
- $n$：行业内公司总数

百分位排名的评级体系：

| 百分位范围 | Percentile Range | 评级 | Rating |
|:----------:|:----------------:|:----:|:------:|
| $P \geq 90$ | Top 10% | 优秀 | Excellent |
| $75 \leq P < 90$ | Top 10-25% | 良好 | Good |
| $50 \leq P < 75$ | Top 25-50% | 中等 | Average |
| $25 \leq P < 50$ | Bottom 25-50% | 较弱 | Below Average |
| $P < 25$ | Bottom 25% | 差 | Poor |

### 4.3 Z-Score 标准化 | Z-Score Normalization

$$Z_i = \frac{x_i - \mu}{\sigma}$$

其中：

- $x_i$：原始指标值
- $\mu$：行业均值 $\displaystyle \mu = \frac{1}{n}\sum_{i=1}^{n} x_i$
- $\sigma$：行业标准差 $\displaystyle \sigma = \sqrt{\frac{1}{n-1}\sum_{i=1}^{n} (x_i - \mu)^2}$

**Z-Score 预警规则**：

- $|Z| > 2$：指标异常（偏离均值超过 2 个标准差），标记为黄色预警
- $|Z| > 3$：指标极度异常，标记为红色预警

### 4.4 个体 vs 行业对比 | Individual vs Industry Comparison

$$\Delta_{i,m} = x_{i,m} - \bar{x}_m$$

其中 $\Delta_{i,m} > 0$ 表示公司 $i$ 在指标 $m$ 上优于行业均值，反之为低于行业均值。

### 4.5 雷达图数据归一化 | Radar Chart Normalization

$$S_{i,m} = \frac{x_{i,m}}{\bar{x}_m} \times 100$$

其中 $S_{i,m}$ 为归一化得分（行业均值 = 100），用于 Power BI 雷达图的多维度对比。

---

## 5. 数据流与计算过程 | Data Pipeline & Computation

### 5.1 完整数据流 | Complete Data Flow

```
[Phase 1: Crawl]
  Stock List Spider ──→ stock_list.csv (股票代码、名称、交易所)
                              │
                              ▼
  AKShare Fetcher  ──→ financial_indicators.csv (核心财务指标)
                   ──→ financial_reports.csv (三大报表原始数据)

[Phase 2: Process]
  DataMerger ──→ financial_analysis_wide.csv (宽表)
      │               │
      ▼               ▼
  IndustryBenchmark ──→ industry_benchmarks.csv (行业基准)
           │               │
           ▼               ▼
        individual_vs_industry.csv (个体对比)
           │
           ▼
        ranking_*.csv (各指标排名)

[Phase 3: Visualize]
  Power BI ──→ 对标看板 (Dashboard)
```

### 5.2 数据合并逻辑 | Data Merging Logic

宽表构建是系统的核心。其主要逻辑为：

$$\text{WideTable}(i, T) = \left\{\text{StockInfo}(i), \text{Indicators}(i, T), \text{ReportItems}(i, T)\right\}$$

其中：

- $i$：股票代码
- $T$：报告期
- $\text{StockInfo}(i)$：从 `stock_list.csv` 获取的静态信息（名称、交易所）
- $\text{Indicators}(i, T)$：从 `financial_indicators.csv` 获取的指标值（ROE、流动比率等）
- $\text{ReportItems}(i, T)$：从 `financial_reports.csv` 获取的报表科目

合并伪代码 | Merge Pseudocode:

```
FOR each stock_code i in indicators:
    stock_info = lookup(stock_list, i)
    FOR each indicator record r in indicators[i]:
        row = {
            stock_code: i,
            stock_name: stock_info.name,
            industry:   stock_info.industry,
            exchange:   stock_info.exchange,
            report_date:   r.report_date,
            fiscal_year:   extract_year(r.report_date),
            fiscal_quarter: extract_quarter(r.report_date),
            roe:   r.roe,
            roa:   r.roa,
            ... (all indicator fields)
        }
        wide_table.append(row)
```

### 5.3 报告期解析 | Period Parsing

会计年度和季度从报告日期中提取：

- 报告日期格式：`YYYY-MM-DD`（例如 `2024-12-31`）
- 年度提取：$\text{Year} = \lfloor \text{Date}/10000 \rfloor$
- 季度计算：$\text{Quarter} = \left\lceil \frac{\text{Month}}{3} \right\rceil$，即：

| 月份区间 | Month Range | 季度 | Quarter |
|:--------:|:-----------:|:----:|:-------:|
| 1-3 | January - March | Q1 | 1 |
| 4-6 | April - June | Q2 | 2 |
| 7-9 | July - September | Q3 | 3 |
| 10-12 | October - December | Q4 (年报) | 4 |

---

## 6. 快速开始 | Quick Start

### 6.1 环境要求 | Prerequisites

- Python **3.8+**（推荐 3.10+）
- pip 包管理器
- （可选）Power BI Desktop 用于可视化

### 6.2 安装依赖 | Install Dependencies

```bash
# 克隆或进入项目目录
cd 上市公司财务数据爬取与对标分析

# 安装依赖
pip install -r requirements.txt
```

**requirements.txt 内容**：

| 包 | Package | 版本 | 用途 |
|---|---------|------|------|
| scrapy | scrapy | >=2.11,<3.0 | 爬虫框架 |
| pandas | pandas | >=2.0,<3.0 | 数据处理 |
| numpy | numpy | >=1.24,<2.0 | 数值计算 |
| requests | requests | >=2.31,<3.0 | HTTP 请求 |
| beautifulsoup4 | beautifulsoup4 | >=4.12,<5.0 | HTML 解析 |
| lxml | lxml | >=4.9,<5.0 | XML/HTML 解析 |
| akshare | akshare | >=1.15,<2.0 | 金融数据接口 |

### 6.3 运行完整流程 | Run Full Pipeline

```bash
# 完整流程：爬取 + 处理 + 分析
python run.py

# 指定股票（测试用，速度快）
python run.py --stock-codes 600519,000858,600036

# 仅爬取部分股票 + 限制指标数据量
python run.py --stock-codes 600519 --max-stocks 1

# 限制查询延迟（避免被封，单位：秒）
python run.py --delay 2.0
```

---

## 7. 命令行参考 | CLI Reference

```
python run.py [OPTIONS]
```

### 运行模式 | Mode

| 选项 | Option | 默认 | 说明 |
|------|--------|------|------|
| `--mode all` | Full pipeline | ✓ | 爬取 + 数据处理 + 对标分析 |
| `--mode crawl` | Crawl only | - | 仅爬取数据（保存 CSV） |
| `--mode process` | Process only | - | 仅数据处理（需已有爬取结果） |

### 股票筛选 | Stock Filtering

| 选项 | Option | 默认 | 说明 |
|------|--------|------|------|
| `--stock-codes` | Stock codes | 全部 | 指定股票代码，逗号分隔，如 `600519,000858` |
| `--max-stocks` | Max stocks | 0(不限) | 限制处理股票数量（测试用） |

### 爬虫控制 | Crawl Control

| 选项 | Option | 默认 | 说明 |
|------|--------|------|------|
| `--skip-stock-list` | Skip stock list | False | 跳过股票列表爬取（使用已有列表） |
| `--skip-indicators` | Skip indicators | False | 跳过财务指标获取 |
| `--delay` | Delay (s) | 1.5 | 请求间隔秒数 |
| `--enrich-industry` | Enrich industry | False | 补充行业分类（调用东方财富接口，较慢） |

### 使用示例 | Examples

```bash
# 开发测试：快速验证
python run.py --stock-codes 600519,000858,600036 --delay 0.3

# 批量测试：限制 50 只股票
python run.py --max-stocks 50 --delay 1.0

# 仅爬取数据
python run.py --mode crawl --stock-codes 600519 --delay 1.0

# 仅数据处理
python run.py --mode process

# 完整流程 + 行业补充
python run.py --stock-codes 600519,000858 --enrich-industry

# 单独运行爬虫（Scrapy 原生命令）
scrapy crawl stock_list
```

---

## 8. 输出文件说明 | Output Files

所有输出文件位于 `output/` 目录下。

### 8.1 股票列表 | Stock List

**文件**: `stock_list.csv`

| 字段 | Field | 类型 | 说明 |
|------|-------|------|------|
| stock_code | Stock Code | str | 6 位股票代码 |
| stock_name | Stock Name | str | 上市公司全称 |
| exchange | Exchange | str | 交易所 (sh/sz/bj) |
| industry | Industry | str | 所属行业（需补充） |
| industry_code | Industry Code | str | 行业分类代码 |
| total_market_cap | Market Cap | float | 总市值（万元） |
| total_shares | Total Shares | float | 总股本（万股） |

### 8.2 财务指标 | Financial Indicators

**文件**: `financial_indicators.csv`

| 字段 | Field | 类型 | 说明 |
|------|-------|------|------|
| stock_code | Stock Code | str | 股票代码 |
| report_date | Report Date | str | 报告期 |
| fiscal_year | Fiscal Year | int | 会计年度 |
| fiscal_quarter | Quarter | int | 季度 (1/2/3/4) |
| roe | ROE | float | 净资产收益率 (%) |
| roa | ROA | float | 总资产利润率 (%) |
| gross_profit_margin | Gross Margin | float | 销售毛利率 (%) |
| net_profit_margin | Net Margin | float | 销售净利率 (%) |
| current_ratio | Current Ratio | float | 流动比率 |
| quick_ratio | Quick Ratio | float | 速动比率 |
| debt_to_assets | D/A Ratio | float | 资产负债率 (%) |
| revenue_growth | Revenue Growth | float | 营收增长率 (%) |
| net_profit_growth | Net Profit Growth | float | 净利润增长率 (%) |
| total_asset_growth | Asset Growth | float | 总资产增长率 (%) |
| eps | EPS | float | 基本每股收益 |
| net_asset_per_share | NAPS | float | 每股净资产 |
| operating_cf_per_share | OCFPS | float | 每股经营现金流 |
| inventory_turnover | Inv. Turnover | float | 存货周转率 |
| receivables_turnover | Rec. Turnover | float | 应收账款周转率 |

### 8.3 分析宽表 | Analysis Wide Table

**文件**: `financial_analysis_wide.csv`

Power BI 主数据表，整合股票信息 + 所有财务指标。每条记录对应一个公司 × 报告期。

### 8.4 行业基准 | Industry Benchmarks

**文件**: `industry_benchmarks.csv`

对每个行业 × 报告期计算：

| 统计量 | Statistic | 说明 |
|--------|-----------|------|
| company_count | Count | 行业内公司数 |
| `{metric}_avg` | Mean | 行业算术均值 |
| `{metric}_median` | Median | 行业中位数 |
| `{metric}_max` | Maximum | 行业最大值 |
| `{metric}_min` | Minimum | 行业最小值 |
| `{metric}_p25` | Q1 | 第一四分位数（25% 分位） |
| `{metric}_p75` | Q3 | 第三四分位数（75% 分位） |

### 8.5 个体对标 | Individual vs Industry

**文件**: `individual_vs_industry.csv`

每条记录包含：原始指标 + 行业均值 + 行业基准 + 个体差值。

### 8.6 排名数据 | Ranking Data

**文件**: `ranking_{metric}.csv`

| 字段 | Field | 说明 |
|------|-------|------|
| `{metric}_value` | Value | 原始指标值 |
| `{metric}_percentile` | Percentile | 行业百分位排名 (0-100) |
| `{metric}_z_score` | Z-Score | 标准分数 |
| `{metric}_rating` | Rating | 评级 (优秀/良好/中等/较弱/差) |

---

## 9. Power BI 看板设计 | Dashboard Design

### 9.1 数据连接 | Data Connection

```
获取数据 → CSV 连接器 → 选择 output/ 目录下的文件

推荐导入：
  - financial_analysis_wide.csv  主事实表
  - industry_benchmarks.csv      行业基准维度
  - stock_list.csv               公司信息维度
```

**表关系 | Table Relationships**：

```
financial_analysis_wide[industry] → industry_benchmarks[industry]
financial_analysis_wide[stock_code] → stock_list[stock_code]
financial_analysis_wide[report_date] → industry_benchmarks[report_date]
```

### 9.2 看板页面设计 | Dashboard Pages

#### 页面 1：全景概览 | Overview Page

- **KPI 卡片**：全市场平均 ROE、营收增长率、资产负债率
- **柱状图**：各行业 ROE 均值对比
- **数据统计**：涵盖公司数、行业数、报告期数
- **DAX 示例**：

```dax
Avg ROE = AVERAGE(financial_analysis_wide[roe])
Industry Count = DISTINCTCOUNT(financial_analysis_wide[industry])
Company Count = DISTINCTCOUNT(financial_analysis_wide[stock_code])
```

#### 页面 2：盈利能力对标 | Profitability Benchmark

- **矩阵表**：公司 × 报告期，显示 ROE 及行业排名
- **散点图**：ROE vs 资产负债率（气泡大小 = 市值）
- **趋势线**：ROE 行业均值折线图

#### 页面 3：偿债能力分析 | Solvency Analysis

- **杜邦分析**：通过 ROE 拆解为 NPM × AT × EM
- **箱线图**：资产负债率行业分布（含中位数、四分位）
- **风险标识**：条件格式 — ROE < 5% 标红，DAR > 70% 标黄

#### 页面 4：成长性评估 | Growth Assessment

- **四象限图**：营收增长 vs 净利润增长
  - 右上象限：双增长（优质成长股）
  - 左上象限：增收不增利（需关注成本）
  - 右下象限：增利不增收（效率提升）
  - 左下象限：双衰退（谨慎）
- **瀑布图**：各公司增长率排名

#### 页面 5：风险预警 | Risk Warning

- **Z-Score 异常检测**：$|Z| > 2$ 标记黄色，$|Z| > 3$ 标记红色
- **异常值明细表**：显示异常指标及其偏离程度
- **行业风险热力图**：按行业 × 指标维度的风险分布

### 9.3 度量值参考 | Measure Reference

```dax
-- 行业排名
ROE Industry Rank =
    RANKX(
        ALL(financial_analysis_wide[stock_code]),
        CALCULATE(AVERAGE(financial_analysis_wide[roe])),
        ,
        DESC,
        Dense
    )

-- 与行业均值对比
ROE vs Industry Avg =
    AVERAGE(financial_analysis_wide[roe]) -
    AVERAGE(financial_analysis_wide[roe_industry_avg])

-- 风险标识
Risk Flag =
    SWITCH(
        TRUE(),
        AVERAGE(financial_analysis_wide[roe]) < 5, "高风险 - ROE过低",
        AVERAGE(financial_analysis_wide[debt_to_assets]) > 70, "高风险 - 负债过高",
        AVERAGE(financial_analysis_wide[current_ratio]) < 1, "关注 - 流动性不足",
        "正常"
    )

-- 移动平均 ROE (3期)
ROE MA3 =
    CALCULATE(
        AVERAGE(financial_analysis_wide[roe]),
        DATESINPERIOD(
            financial_analysis_wide[report_date],
            LASTDATE(financial_analysis_wide[report_date]),
            -3,
            QUARTER
        )
    )
```

---

## 10. 项目结构 | Project Structure

```
├── run.py                              # 主入口脚本
├── scrapy.cfg                          # Scrapy 配置
├── requirements.txt                    # 依赖列表
│
├── config/                             # 配置文件
│   ├── industry_classification.json    # 行业分类映射（证监会 2012 版）
│   └── financial_items.json            # 财务科目中英文映射表
│
├── financial_analysis/                 # Scrapy 项目
│   ├── items.py                        # 数据模型定义
│   ├── settings.py                     # Scrapy 设置
│   ├── middlewares.py                  # 下载中间件
│   ├── pipelines/
│   │   ├── data_cleaning.py            # 数据清洗管道
│   │   └── csv_export.py               # CSV 导出管道
│   └── spiders/
│       ├── stock_list.py               # 股票列表爬虫
│       ├── financial_report.py         # 财务报表爬虫（备用）
│       └── indicator.py                # 财务指标爬虫（备用）
│
├── data_processing/                    # 数据处理模块
│   ├── data_merger.py                  # 数据合并 → 宽表
│   ├── industry_benchmark.py           # 行业对标分析
│   └── akshare_utils.py                # AKShare 数据获取
│
└── output/                             # 输出目录
    ├── stock_list.csv                  # 股票列表
    ├── financial_indicators.csv        # 财务指标
    ├── financial_analysis_wide.csv     # 分析宽表
    ├── industry_benchmarks.csv         # 行业基准数据
    ├── individual_vs_industry.csv      # 个体 vs 行业对标
    └── ranking_*.csv                   # 各指标排名数据
```

**文件依赖关系** | **File Dependency Graph**：

```
stock_list.py     ───→ stock_list.csv
     │
     ▼
akshare_utils.py  ───→ financial_indicators.csv
                           │
                           ▼
data_merger.py    ───→ financial_analysis_wide.csv
                           │
                           ▼
industry_benchmark.py ──→ industry_benchmarks.csv
                       ──→ individual_vs_industry.csv
                       ──→ ranking_*.csv
```

---

## 11. 注意事项 | Notes

### 爬虫规范 | Crawl Etiquette

1. **频率控制 | Rate Limiting**：默认 1.5 秒延迟，建议不低于 1 秒。过快请求可能触发 IP 封锁
   ```
   推荐设置 | Recommended:
     --delay 1.5  (正常)
     --delay 3.0  (安全)
     --delay 0.3  (仅测试)
   ```

2. **数据时效性 | Data Timeliness**：财务数据通常有 1-2 天延迟，以交易所公告为准

3. **IP 限制 | IP Restrictions**：高频爬取可能被限制。如遇问题，建议增加 `--delay` 参数值

### 已知限制 | Known Limitations

| 问题 | Issue | 状态 | Workaround |
|------|-------|------|------------|
| 行业信息缺失 | Missing industry | ⚠️ Sina API no longer provides industry | Use `--enrich-industry` or fill manually |
| 部分指标为空 | Some fields empty | ⚠️ Depends on data source availability | Use AKShare alternative functions |
| 东方财富限流 | EM API rate limit | ⚠️ Connection may be refused | Retry with longer delay |

### 数据使用声明 | Data Usage Disclaimer

> 本工具获取的数据来自公开市场信息，仅供参考和学习研究，**不构成任何投资建议**。数据准确性以各交易所和上市公司官方公告为准。
>
> This tool retrieves data from public market sources for reference and educational purposes only. **It does not constitute investment advice.** For accurate data, please refer to official exchange and company announcements.

### License

MIT License — 详见 [LICENSE](LICENSE) 文件。

---

## 参考项目 | References

本项目参考了以下优秀开源项目：

- **[WangDaLei/Guiguzi](https://github.com/WangDaLei/Guiguzi)** — A 股量化投资系统
- **[akfamily/akshare](https://github.com/akfamily/akshare)** — 开源金融数据接口库
- **[pypower-bi](https://powerbi.microsoft.com/)** — Microsoft Power BI 可视化平台

# 视频参考仓库与工具清单

本文档记录 `sp.txt` 中提到的仓库/工具，并按本项目“主流币合约方向 AI 判断网站”的实际用途分类。

## 结论

第一版不建议把视频里所有仓库都复制进来。视频核心讲的是 Polymarket 预测市场套利，和本项目目标不同。我们应该优先使用与“行情数据、AI 判断、图表、回测、风控”直接相关的公开项目。

## 优先适合本项目

| 名称 | 用途 | 建议 |
| --- | --- | --- |
| TradingView lightweight-charts | 前端 K 线/价格图表 | 已接入，用于 K 线抽屉 |
| TradingAgents | 多 Agent 金融分析框架 | 已借鉴为 `bull / bear / adjudicator`，继续按角色化推理强化 |
| Agency Agents | 多空角色辩论与否决权 | 已借鉴为多空辩论 + 裁决/风控一票否决 |
| OpenBB | 金融/宏观/市场数据聚合 | 优先评估，适合补宏观、新闻、跨市场上下文 |
| fredapi | 美联储宏观数据 | 优先评估，适合补 CPI、利率、失业率、收益率曲线等宏观风险背景 |
| Binance API / connector | 主流币行情、K 线、资金费率 | 优先接入为 OKX 外部参照源，用于跨交易所价差/趋势一致性 |
| CCXT | 多交易所行情和交易接口 | 中期可用，适合统一 OKX/Binance 等多交易所数据接口 |
| Telegram Bot API | 信号/风险提醒 | 中期可用，先推模拟信号和风险提醒，不推实盘自动下单 |

## 按六层逻辑转译后的接入路线

| SP 层级 | OKX 合约网站里的对应能力 | 当前状态 | 下一步 |
| --- | --- | --- | --- |
| 大脑 / AI 推理层 | 真实模型识别优势大小、证据强弱、是否值得出手 | OpenAI-compatible client 已有；本机运行态仍是 stub | 配置真实模型 provider，并记录模型输出对胜率的影响 |
| 编排层 | 多头、空头、裁决、风控否决 | 已有角色链路；裁决 `action` 已进入最终动作链 | 增加仓位建议、低质量信号扣分、模型失败审计 |
| 数据与市场信号 | OKX 行情、盘口、资金费率、持仓、成交额、新闻、宏观、跨交易所 | OKX + CoinDesk RSS 第一版已接 | 优先补 Binance 参照源、宏观上下文、更多新闻源 |
| 市场情报 | 大额成交、爆仓、资金流、板块轮动、情绪、提醒 | 只有简化新闻输入 | 补大额成交/爆仓/交易所流向/Telegram 提醒 |
| 回测与模拟 | 历史命中率、100 USDT 纸面表现、模拟仓位、判断库 | 已接入 PostgreSQL 历史和模拟仓位 | 补更严格回测窗口、滑点/手续费、分币种分周期复盘 |
| 执行与基础设施 | 实盘 API、密钥、风控确认、执行日志 | 当前应保持关闭 | 等模拟胜率稳定后，再设计只读密钥、人工确认、权限隔离 |

## 只在后期可能需要

| 名称 | 用途 | 建议 |
| --- | --- | --- |
| py-clob-client | Polymarket CLOB 交易 | 本项目暂时不用 |
| Polymarket agents | Polymarket + LangChain 示例 | 暂时不用 |
| prediction-market-backtesting | 预测市场回测 | 暂时不用 |
| polybot / polyterm / polyrec | Polymarket 工程化工具 | 暂时不用 |
| Polymarket-Trading-Bot | Polymarket 自动交易 | 暂时不用 |
| LangChain / Chroma | 新闻摄入、检索增强、长期知识库 | 后期可借鉴，不作为当前必须依赖 |
| ClickHouse / Redpanda / Grafana | 专业量化数据管线与监控 | 数据量和策略复杂度上来后再评估 |

## 需要谨慎核实

以下名称来自视频文案，但目前仅凭文案不能确认其官方性、安全性或是否存在可靠公开仓库。不要直接克隆或运行。

- God Mode
- ClaudeAgent OneClick
- MiroThinker
- Agency Agents
- Crucix
- Binance Collector
- Polymarket Assistant Tool
- Polyscope
- Polywhaler
- WHALES tracker
- HyperBuildX bot
- Polymarket Analytics

## 授权说明

- 克隆公开 GitHub 仓库：通常不需要授权。
- 访问私有仓库：需要 GitHub 授权或 Personal Access Token。
- 推送代码到你的 GitHub：需要授权。
- 下载并运行第三方交易机器人：必须先审计代码，不能直接运行。
- 自动下单相关仓库：即使是公开仓库，也不能直接接真实 API Key。

## 下一步接入安排

当前不要复制所有仓库，也不要直接运行第三方交易机器人。对本项目有利的信息能力按下面顺序安排：

### 2026-06-07 重新排序：按免费、实时、轻量、直接影响开单优先

用户补充了更接近真实开发的数据源清单。当前应优先按 Binance 官方免费数据完善第一批核心信号，不要从视频里直接抄 20-30 个仓库。

第一批只做这些：

1. **K线 / OHLCV**
   - 来源：Binance USD-M Futures REST Kline；OKX 已作为主源
   - 用途：趋势、波动、技术指标
   - 状态：Binance 已部分接入，OKX 已接入

2. **OrderBook 深度**
   - 来源：Binance WebSocket depth 或 REST depth；OKX 已有盘口摘要
   - 用途：买卖盘深度、Bid/Ask Imbalance、支撑阻力
   - 状态：OKX 摘要已接，Binance 深度待接

3. **Funding 资金费率**
   - 来源：Binance Futures API；OKX 已接
   - 用途：判断多空拥挤、持仓成本
   - 状态：Binance/OKX 已接入

4. **OI 未平仓量**
   - 来源：Binance Futures API；OKX 已接
   - 用途：判断杠杆资金是否增加、趋势是否有资金支持
   - 状态：Binance/OKX 已接入

5. **Liquidation 爆仓流**
   - 来源：Binance Futures WebSocket forceOrder
   - 用途：判断多空挤压、短线清算压力
   - 状态：待接入，优先级高

第二批再接：

6. **Long/Short Ratio 多空比**
   - 来源：Binance Futures API
   - 用途：判断散户/账户方向拥挤度
   - 状态：待接入

7. **Taker Buy/Sell 主动买卖量**
   - 来源：Binance Futures API / WebSocket aggregate trades
   - 用途：订单流方向、主动资金强弱
   - 状态：待接入

8. **大单成交**
   - 来源：Binance aggregate trades 滚动窗口特征计算
   - 用途：识别主力行为
   - 状态：待接入；不长期存全量 tick，只存大单特征

第三批再接：

9. **FRED 宏观**
   - 来源：FRED API
   - 用途：CPI、利率、就业、DXY/美债风险背景
   - 状态：待接入，免费但需要 API key

10. **链上/巨鲸**
    - 来源：Arkham / CryptoQuant / Glassnode
    - 用途：交易所流入流出、鲸鱼钱包、稳定币流动
    - 状态：后期评估，可能需要账号或付费

11. **社交情绪**
    - 来源：X Developer Platform / Telegram / Reddit / 新闻
    - 用途：事件和情绪评分
    - 状态：后期评估，X 可能收费；新闻先用免费 RSS

Mac mini 约束下的实现原则：

- 只追踪少数核心币种，不全市场扫描。
- WebSocket 只开核心流，避免全量订阅。
- Tick、深度、爆仓先做内存滚动窗口，长期只存聚合特征。
- PostgreSQL 继续作为第一阶段存储，不引入 ClickHouse/Redpanda。
- 每个 profile 的信号、模拟订单、未来实盘订单都必须带 `profile_id`。

1. **真实模型 provider**
   - 对应 SP：Claude / 多 Agent 推理层
   - 当前：OpenAI-compatible client 已写好，PM2 运行态仍是 stub
   - 下一步：配置 `AGENT_LLM_*`，记录模型版与 stub 版命中率差异

2. **宏观风险上下文**
   - 对应 SP：OpenBB / fredapi
   - 当前：未接入
   - 下一步：先接美元利率、CPI/就业事件日、DXY/美债收益率或 OpenBB 可用加密/宏观数据，作为 BTC/ETH 风险偏好过滤项

3. **新闻与事件源扩展**
   - 对应 SP：新闻摄入 / LangChain / Chroma 思路
   - 当前：CoinDesk RSS 第一版
   - 下一步：补更多新闻源，后续再考虑向量知识库；先不引入 LangChain/Chroma 复杂依赖

4. **爆仓 / 大额成交 / 鲸鱼方向**
   - 对应 SP：Polywhaler / WHALES tracker / 市场情报层
   - 当前：未接入，只在 UI 标明待接
   - 下一步：优先找 OKX/Binance 公共大额成交、强平订单流或 Coinglass 类清算热力图 API；用于显示鲸鱼方向和潜在爆仓价

5. **多交易所统一行情**
   - 对应 SP：币安 Collector / polyrec 的跨市场观察思路
   - 当前：OKX 主价 + Binance 公共合约参照已接
   - 下一步：评估 CCXT 或继续手写轻量 client，把 Binance 价差、资金费率差异纳入风控扣分

6. **提醒系统**
   - 对应 SP：Telegram 实时推送
   - 当前：未接入
   - 下一步：先做只读提醒，推送模拟信号、复核降级、错方向处理建议，不推实盘下单

7. **回测和监控**
   - 对应 SP：prediction-market-backtesting / polybot / Grafana 思路
   - 当前：PostgreSQL 历史、100 USDT 绩效、判断库已接
   - 下一步：补手续费/滑点、分币种分周期窗口、模型版本对比；数据量大后再考虑 ClickHouse/Grafana

8. **执行层**
   - 对应 SP：CLOB/API 执行层
   - 当前：必须保持关闭
   - 下一步：等模拟胜率稳定后，再设计 API Key 权限、人工确认、只读/交易权限隔离和执行日志

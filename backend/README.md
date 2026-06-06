# AI Futures Backend

## 真实模型角色接入

后端现在支持两种角色推理模式：

1. 默认本地模式  
   未配置模型环境变量时，系统自动使用本地 `StubAgentClient`。

2. 远端模型模式  
   配置下面 3 个环境变量后，`bull / bear / adjudicator` 会自动切到 OpenAI 兼容接口：

```bash
export AGENT_LLM_BASE_URL="https://your-gateway.example/v1"
export AGENT_LLM_API_KEY="your-key"
export AGENT_LLM_MODEL="your-model-name"
```

可选：

```bash
export AGENT_LLM_TIMEOUT="20"
```

## 适配说明

- 只要接口兼容 `POST /chat/completions` 即可
- 返回内容建议直接输出 JSON
- 系统会要求模型用中文返回：

```json
{
  "summary": "一句话总结",
  "confidence": 65,
  "action": "继续观察",
  "evidence_points": ["证据1", "证据2", "证据3"]
}
```

## 当前策略

- 有配置：优先走远端模型
- `adjudicator` 的 `action` 会进入最终动作链路，允许模型在证据不足时先压成 `继续观察`
- 调用失败：自动回退本地规则角色
- 没配置：直接用本地规则角色

这样可以保证服务不会因为模型网关异常而完全停摆。

## 本地三人配置

前端目前支持三个本地 profile：

- `rui`
- `user2`
- `user3`

每个 profile 都默认只跑模拟，不会实盘下单。可以用环境变量单独设置资金、杠杆和风险比例：

```bash
export PROFILE_RUI_ACCOUNT_CAPITAL="1000"
export PROFILE_RUI_MAX_LEVERAGE="10"
export PROFILE_RUI_TRIAL_RISK_PCT="0.002"
export PROFILE_RUI_STANDARD_RISK_PCT="0.005"
export PROFILE_RUI_STRONG_RISK_PCT="0.01"
export PROFILE_RUI_MAX_SINGLE_RISK_PCT="0.012"
export PROFILE_RUI_SIMULATION_ONLY="true"
export PROFILE_RUI_LIVE_ENABLED="false"
```

另外两个人把前缀换成 `PROFILE_USER2_` 或 `PROFILE_USER3_` 即可。

说明：

- `ACCOUNT_CAPITAL` 是开单计划计算用的账户本金。
- `MAX_LEVERAGE` 是仓位计划里的最大杠杆，不代表已经真实下单。
- `TRIAL_RISK_PCT / STANDARD_RISK_PCT / STRONG_RISK_PCT` 是不同信号等级的单笔风险比例。
- `MAX_SINGLE_RISK_PCT` 是单笔最大亏损上限。
- `SIMULATION_ONLY=true` 时，即使 `LIVE_ENABLED=true` 也不会开放实盘。

## 本地交易所 API 密钥骨架

后端已经提供每个 profile 独立保存交易所 API 密钥的本地骨架，但当前仍只用于后续自动化准备，不会打开实盘下单。

默认保存路径：

```bash
.local/profile_secrets.json
```

可以改成其他本机路径：

```bash
export PROFILE_SECRET_STORE_PATH="/Users/rui/.ai-futures/profile_secrets.json"
```

查询某个 profile 是否配置了某交易所：

```bash
curl 'http://127.0.0.1:8000/api/profiles/rui/exchange-credentials?exchange=okx'
```

保存密钥：

```bash
curl -X PUT 'http://127.0.0.1:8000/api/profiles/rui/exchange-credentials' \
  -H 'Content-Type: application/json' \
  -d '{
    "exchange": "okx",
    "api_key": "your-api-key",
    "api_secret": "your-api-secret",
    "passphrase": "your-okx-passphrase"
  }'
```

安全边界：

- API 响应只返回 `configured`、脱敏后的 `api_key_masked` 和 `passphrase_configured`。
- 响应永远不返回明文 `api_secret` 或 `passphrase`。
- `.local/` 已加入 `.gitignore`，不要把密钥文件提交到 GitHub。
- 当前 profile 默认 `SIMULATION_ONLY=true`，密钥保存不等于实盘已经启用。

## Binance 强平监听

后端已经接入轻量订单流和强平数据窗口，避免在 Mac mini 上做全量 tick / order book 长期归档。

### 订单流采集

订单流采集器默认开启，使用 Binance `/fapi/v1/aggTrades` 低频轮询选定币种，并把摘要放到内存里：

```bash
export BINANCE_ORDER_FLOW_COLLECTOR_ENABLED="true"
export BINANCE_ORDER_FLOW_COLLECTOR_COINS="BTC,ETH,SOL,BNB,XRP"
export BINANCE_ORDER_FLOW_COLLECTOR_INTERVAL="15"
export BINANCE_ORDER_FLOW_COLLECTOR_LIMIT="120"
export BINANCE_LARGE_TRADE_THRESHOLD_USD="50000"
```

采集器只保存摘要：

- 主动买入金额
- 主动卖出金额
- 订单流失衡
- 大单数量
- 大单买卖方向
- 最大成交单

### 强平监听

强平数据窗口已经接好。实时 WebSocket 监听默认关闭，避免本地 Mac mini 长期运行时被不稳定网络或额外连接拖累。

打开监听：

```bash
export BINANCE_LIQUIDATION_MONITOR_ENABLED="true"
export BINANCE_LIQUIDATION_MONITOR_COINS="BTC,ETH,SOL,BNB,XRP"
```

当前使用 Binance USD-M Futures 的 `<symbol>@forceOrder` 强平流，只订阅配置里的币种，不扫全市场。后端会把最近窗口里的：

- 多头强平金额
- 空头强平金额
- 强平压力
- 最大强平单

写入 AI 参考来源，并参与风险 / 机会评分。

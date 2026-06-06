# 项目交接说明

## 项目定位
- 项目名称：AI 主流币合约方向判断系统
- 当前交易所：OKX
- 当前阶段：模拟判断 / 模拟执行优先
- 产品目标：
  - 持续采集行情与证据
  - 让多头 / 空头 / 裁决逻辑给出方向
  - 用风控过滤低质量单子
  - 通过历史记录和判断库不断提高模拟胜率

## 重点原则
- 不是跟单系统
- 不是 Polymarket 套利系统
- 不是先做实盘
- 先提高模拟阶段赢面，再考虑实操
- 资本保护优先于单笔激进收益

## 关键上下文文件
同事接手前先读这 3 个文件：

1. `task_plan.md`
2. `findings.md`
3. `progress.md`

这 3 个文件已经记录了：
- 项目目标
- 已完成阶段
- 当前后端能力
- 历史判断 / 判断库 / 模拟执行逻辑
- 最近修复和验证结果

## 主要代码目录
- 前端：`ai-futures-terminal/`
- 后端：`backend/`
- 设计规格：`docs/superpowers/specs/2026-06-06-ai-single-order-system-design.md`
- MVP 计划：`docs/superpowers/plans/2026-06-06-ai-single-order-system-mvp-plan.md`
- 视频提炼材料：`sp.txt`
- 仓库思路清单：`docs/repository-inventory.md`

## 当前本地运行方式
前端：
- URL: `http://127.0.0.1:5173/`

后端：
- URL: `http://127.0.0.1:8000/`
- 健康检查：`http://127.0.0.1:8000/health`

PM2 进程：
- `ai-futures-frontend`
- `ai-futures-backend`

常用命令：

```bash
pm2 list
pm2 logs ai-futures-backend
pm2 logs ai-futures-frontend
pm2 restart ai-futures-backend
pm2 restart ai-futures-frontend
```

## 当前后端已具备能力
- OKX K线
- 资金费率
- 持仓量
- 24H 成交额
- 订单簿摘要
- 新闻输入第一版
- bull / bear / adjudicator 骨架
- 多周期一致性过滤
- 历史快照持久化（PostgreSQL）
- 历史表现统计（100 USDT 基准）
- 判断库 / 教训库
- 模拟仓位接口
- AI 求助 / 错方向处理接口

## 当前核心接口
- `GET /health`
- `GET /api/signals/{coin}?timeframe=15m`
- `GET /api/candles/{coin}?timeframe=15m&limit=48`
- `GET /api/history/snapshots?limit=20`
- `GET /api/history/summary`
- `GET /api/history/performance?limit=100`
- `GET /api/history/judgment-library?limit=200`
- `POST /api/positions/simulate`
- `GET /api/positions?limit=20`
- `POST /api/ai-help/wrong-way`

## 当前最重要的未完成项
1. 把 stub 的 bull / bear / adjudicator 接到真实模型
2. 补更多真正提升赢面的证据源，而不是继续堆展示
3. 继续强化历史教训对未来判断的压制
4. 丰富错方向处理逻辑
5. 让模拟阶段筛单更严，减少低质量出手

## 交接建议
最简单的做法是把整个项目目录直接发给同事：

`/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人`

同时明确让对方先看：
- `HANDOFF.md`
- `task_plan.md`
- `findings.md`
- `progress.md`

## 如果要补充“历史对话”
优先级建议：

1. 直接把这 4 个文件给对方看  
   这已经比纯聊天记录更有条理。

2. 再补几条你觉得关键的聊天截图 / 文本  
   特别是这些主题：
   - 项目不是跟单
   - 目标是提高模拟赢面
   - SP 里重在逻辑，不是照抄仓库
   - 资本保护优先

3. 如果 Codex 支持复制线程内容  
   可以把关键片段另存成一个文本文件一起发给同事。

## 交接时最重要的一句话
“先提升模拟判断质量和历史命中率，再考虑实盘自动化。”

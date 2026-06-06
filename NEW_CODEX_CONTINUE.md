# New Codex Continue Guide

## 你现在接手的是什么

你接手的是一个已经跑起来的本地项目，不是从零开始的新项目。

机器、代码、数据库、PM2 进程、环境都不变，只是换了 Codex 账号和操作人。

所以你的任务不是重新理解需求、重新搭环境、重新设计系统，而是：

**在当前进度上继续往下做。**

---

## 先做什么

开始前请先读这几个文件，按顺序：

1. `/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/HANDOFF.md`
2. `/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/同事接手说明.txt`
3. `/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/task_plan.md`
4. `/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/findings.md`
5. `/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/progress.md`

如果要处理 K 线历史记录 UI，再读：

6. `/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/docs/handoffs/2026-06-07-kline-history-ui-requirements.md`

---

## 当前项目真实目标

这是一个：

**OKX 主流币合约 AI 判断系统**

当前核心不是做跟单，不是做 Polymarket 套利，也不是急着做实盘。

当前优先级是：

1. 提高模拟判断质量
2. 提高历史命中率
3. 让系统更会过滤低质量单子
4. 让历史教训真正约束后续判断
5. 再考虑真实模型和更丰富的数据源

换句话说：

**先把模拟赢面做上去，才有资格谈实操。**

---

## 当前已经完成到哪里

### 后端已经具备

- OKX K线
- 资金费率
- 持仓量
- 24H 成交额
- 订单簿摘要
- 新闻输入第一版
- bull / bear / adjudicator 骨架
- 多周期一致性过滤
- PostgreSQL 历史快照持久化
- 历史表现统计（100 USDT 基准）
- 判断库 / 教训库
- 模拟仓位接口
- AI 求助 / 错方向处理接口

### 前端已经具备

- 中文主界面
- 币种 / 周期切换
- AI 最终结论卡
- K 线抽屉
- 历史命中率展示
- 历史亏盈展示
- AI 参考来源
- AI 求助入口

---

## 当前真正没做完的重点

请优先做这些，不要先花大量时间做表层 UI：

### 第一优先级

1. 把 bull / bear / adjudicator 从 stub 接到真实模型
2. 接更多真正能提高赢面的证据源
3. 继续强化判断库 / 教训库对未来判断的压制
4. 丰富错方向处理逻辑
5. 提高低质量信号过滤能力

### 第二优先级

6. 补更多 SP 风格的信息来源，但按业务重构，不是照抄仓库
7. 继续优化历史分析和复盘口径
8. 必要时再做前端整理

### 当前不该优先做的

- 不要先大改页面风格
- 不要先做花哨动画
- 不要先冲实盘自动下单
- 不要被 Polymarket 生态带偏

---

## 最近新增的关键能力

最近已经完成但容易被忽略的点：

1. `POST /api/ai-help/wrong-way`
   - 错方向时可基于当前价格、盘口、更大周期、历史教训给出处理建议

2. 多周期一致性过滤
   - 短周期和更大周期冲突时，风控会压成 `继续观察`

3. 判断库已经回流进决策链
   - 某个币种 + 周期 + 方向如果历史错误偏多，会影响新判断

4. 历史表现按 100 USDT 统一口径输出
   - 方便比较不同判断质量

---

## 当前服务状态

### 前端
- `http://127.0.0.1:5173/`

### 后端
- `http://127.0.0.1:8000/`

### 健康检查
- `http://127.0.0.1:8000/health`

---

## 常用命令

```bash
pm2 list
pm2 logs ai-futures-backend
pm2 logs ai-futures-frontend
pm2 restart ai-futures-backend
pm2 restart ai-futures-frontend
```

后端测试：

```bash
cd /Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/backend
uv run pytest -q
```

前端构建：

```bash
cd /Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/ai-futures-terminal
npm run build
```

---

## 继续推进时的工作规则

1. 不要推倒重来
2. 基于当前文件继续做
3. 每完成一个重要阶段，更新：
   - `task_plan.md`
   - `findings.md`
   - `progress.md`
4. 优先做影响判断质量和模拟胜率的能力
5. 前端只做必要整理，不要盖过核心逻辑工作

---

## 你现在最应该做的下一步

推荐从下面这条开始继续：

### 推荐下一步

**把真实模型接进 bull / bear / adjudicator**

原因：

- 现在多角色链路已经有骨架
- 也已经有判断库、历史、风控、错方向处理
- 继续提升系统质量，最值钱的一步就是让角色输出从 stub 变成真实推理

如果暂时不接模型，第二选择是：

### 备选下一步

**增强证据源**

比如继续补：

- 更稳定的行业新闻输入
- 更结构化的宏观上下文
- 更明确的趋势 / 盘口 / 资金联合证据

---

## 如果你要处理 K 线历史记录 UI

这不是当前最高优先级，但需求已经明确写好。

请读取：

`/Users/rui/Desktop/zhuan10BTC/CODEX/AI预告机器人/docs/handoffs/2026-06-07-kline-history-ui-requirements.md`

重点是把它改成：

- 像订单列表
- 一行一条
- 先看时间 / 方向 / 盈亏 / 结果
- 详情再展开

---

## 最后的执行要求

请不要停在分析。

读完上述文件后：

1. 先总结当前项目状态
2. 再直接选择“最重要的下一步”继续实现
3. 做完后更新 planning 文件

这个项目的价值不在“会说”，而在**让模拟阶段的赢面越来越高**。

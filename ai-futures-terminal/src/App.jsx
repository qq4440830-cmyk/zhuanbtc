import { useEffect, useMemo, useRef, useState } from "react";
import { CandlestickSeries, ColorType, createChart } from "lightweight-charts";

const coins = ["BTC", "ETH", "SOL", "BNB", "XRP"];
const timeframes = ["1分钟", "5分钟", "15分钟", "30分钟", "1小时", "4小时", "日线"];
const profiles = [
  { id: "rui", label: "Rui" },
  { id: "user2", label: "用户2" },
  { id: "user3", label: "用户3" },
];
const capitalPresets = [100, 200, 300, 500, 1000];

const loadingSignal = {
  direction: "观望",
  confidence: 0,
  price: "同步中",
  entry: "等待实时行情",
  stop: "-",
  target: "-",
  risk: "同步中",
  action: "等待",
  reason: ["正在连接 OKX 实时行情和合约数据。"],
  funding_rate: "-",
  open_interest: "-",
  volume_24h: "-",
  news_context: "等待事件输入",
  bull_case: "",
  bear_case: "",
  final_verdict: "",
  auditor_case: "",
  reference_sources: [],
  wrong_way_plan: null,
  order_plan: null,
  market_brief: null,
};

const timeframeApiKeys = {
  "1分钟": "1m",
  "5分钟": "5m",
  "15分钟": "15m",
  "30分钟": "30m",
  "1小时": "1h",
  "4小时": "4h",
  "日线": "1d",
};

const timeframeDurations = {
  "1分钟": 60,
  "5分钟": 5 * 60,
  "15分钟": 15 * 60,
  "30分钟": 30 * 60,
  "1小时": 60 * 60,
  "4小时": 4 * 60 * 60,
  "日线": 24 * 60 * 60,
};

const signalMatrix = {
  BTC: {
    "1分钟": { direction: "观望", confidence: 52, price: "68,420", entry: "等待 68,500 放量突破", stop: "-", target: "-", risk: "高", action: "不追单", reason: ["1分钟波动太快，连续假突破较多。", "成交量没有同步放大，AI 暂时过滤。", "适合等待 5分钟结构确认后再看。"] },
    "5分钟": { direction: "偏多", confidence: 64, price: "68,420", entry: "68,260 - 68,460", stop: "68,030", target: "68,860", risk: "中高", action: "轻仓关注", reason: ["5分钟重新站上短均线。", "回踩低点逐步抬高。", "但上方阻力近，仓位不宜过大。"] },
    "15分钟": { direction: "偏多", confidence: 72, price: "68,420", entry: "68,120 - 68,520", stop: "67,760", target: "69,180 / 70,050", risk: "中等", action: "等待回踩", reason: ["15分钟趋势结构偏多。", "资金费率温和，没有明显过热。", "67,850 附近有两次承接。"] },
    "30分钟": { direction: "偏多", confidence: 76, price: "68,420", entry: "68,000 - 68,380", stop: "67,520", target: "69,500", risk: "中等", action: "可关注", reason: ["30分钟上升通道保持完整。", "成交量配合度较好。", "只要不跌破 67,520，偏多逻辑仍成立。"] },
    "1小时": { direction: "偏多", confidence: 78, price: "68,420", entry: "68,120 - 68,520", stop: "67,760", target: "69,180 / 70,050", risk: "中等", action: "可关注", reason: ["1小时重新站回 EMA21。", "多空比小幅偏多但未拥挤。", "AI 判断回踩后继续上行概率更高。"] },
    "4小时": { direction: "观望", confidence: 58, price: "68,420", entry: "等待 69,200 突破", stop: "-", target: "-", risk: "中等", action: "等确认", reason: ["4小时仍在箱体中部。", "当前位置追多追空都不划算。", "突破 69,200 或跌破 67,500 后方向更清楚。"] },
    "日线": { direction: "偏多", confidence: 69, price: "68,420", entry: "66,800 - 68,000", stop: "65,900", target: "72,000", risk: "中等", action: "低吸思路", reason: ["日线大结构仍偏多。", "趋势没有出现明显破坏。", "更适合回调分批，而不是短线追高。"] },
  },
  ETH: {
    "1分钟": { direction: "观望", confidence: 49, price: "3,685", entry: "无", stop: "-", target: "-", risk: "高", action: "过滤", reason: ["短周期噪音较大。", "当前没有清晰方向。", "AI 不建议为了交易而交易。"] },
    "5分钟": { direction: "观望", confidence: 55, price: "3,685", entry: "等待 3,705", stop: "-", target: "-", risk: "中高", action: "等突破", reason: ["价格靠近压力区。", "量能不足。", "需要突破后再判断。"] },
    "15分钟": { direction: "偏空", confidence: 62, price: "3,685", entry: "3,695 - 3,710", stop: "3,728", target: "3,640", risk: "中等", action: "反弹观察", reason: ["15分钟反弹力度偏弱。", "高点没有继续抬高。", "若 BTC 转弱，ETH 更容易回落。"] },
    "30分钟": { direction: "观望", confidence: 57, price: "3,685", entry: "无", stop: "-", target: "-", risk: "中等", action: "等待", reason: ["30分钟区间震荡。", "上方压力和下方支撑距离都较近。", "盈亏比暂时不够。"] },
    "1小时": { direction: "观望", confidence: 54, price: "3,685", entry: "等待突破", stop: "-", target: "-", risk: "偏高", action: "暂不建议", reason: ["1小时结构没有 BTC 强。", "资金没有明显流入。", "AI 选择过滤该信号。"] },
    "4小时": { direction: "偏多", confidence: 67, price: "3,685", entry: "3,600 - 3,660", stop: "3,520", target: "3,820", risk: "中等", action: "回踩关注", reason: ["4小时低点仍在抬高。", "回调空间比追多更合理。", "适合等支撑位确认。"] },
    "日线": { direction: "偏多", confidence: 65, price: "3,685", entry: "3,520 - 3,620", stop: "3,430", target: "3,950", risk: "中等", action: "波段关注", reason: ["日线趋势未破。", "整体跟随 BTC 偏强。", "等待回踩比追涨更稳。"] },
  },
  SOL: {
    "1分钟": { direction: "偏多", confidence: 61, price: "162.48", entry: "162.0 - 162.8", stop: "161.2", target: "164.2", risk: "高", action: "轻仓快进快出", reason: ["短线动量强。", "但 1分钟信号容易失效。", "必须严格止损。"] },
    "5分钟": { direction: "偏多", confidence: 69, price: "162.48", entry: "160.8 - 162.5", stop: "159.6", target: "166.0", risk: "中等", action: "可关注", reason: ["5分钟突破后回踩未破。", "成交量较 BTC 更活跃。", "AI 判断延续概率较高。"] },
    "15分钟": { direction: "偏多", confidence: 74, price: "162.48", entry: "160.20 - 163.00", stop: "158.40", target: "166.80 / 170.50", risk: "中等", action: "可关注", reason: ["15分钟趋势最清晰。", "强势币回调承接明显。", "上方仍有空间。"] },
    "30分钟": { direction: "偏多", confidence: 71, price: "162.48", entry: "159.8 - 162.0", stop: "158.0", target: "169.5", risk: "中等", action: "等待回踩", reason: ["30分钟多头排列。", "当前位置略高。", "等回踩更有盈亏比。"] },
    "1小时": { direction: "偏多", confidence: 70, price: "162.48", entry: "160.0 - 162.2", stop: "157.6", target: "171.0", risk: "中等", action: "趋势跟随", reason: ["1小时结构强于大盘。", "资金流入活跃。", "止损空间可控。"] },
    "4小时": { direction: "观望", confidence: 56, price: "162.48", entry: "等待 170 突破", stop: "-", target: "-", risk: "中等", action: "等确认", reason: ["4小时接近前高压力。", "追多性价比下降。", "需要突破后确认。"] },
    "日线": { direction: "偏多", confidence: 68, price: "162.48", entry: "152 - 158", stop: "146", target: "180", risk: "中等", action: "波段关注", reason: ["日线仍保持强势。", "适合回调关注。", "不建议在压力位重仓。"] },
  },
  BNB: {
    "1分钟": { direction: "观望", confidence: 50, price: "611.8", entry: "无", stop: "-", target: "-", risk: "高", action: "过滤", reason: ["短线方向混乱。", "成交不活跃。", "AI 暂不发信号。"] },
    "5分钟": { direction: "偏空", confidence: 60, price: "611.8", entry: "613 - 615", stop: "617.5", target: "607", risk: "中高", action: "等待反弹", reason: ["5分钟反弹弱。", "上方卖压明显。", "需要等待更好的入场。"] },
    "15分钟": { direction: "偏空", confidence: 66, price: "611.8", entry: "614.0 - 617.5", stop: "621.2", target: "607.8 / 602.5", risk: "中等", action: "等待确认", reason: ["15分钟高点下移。", "多头反弹缺少量能。", "跌破 610 后空头更清楚。"] },
    "30分钟": { direction: "偏空", confidence: 63, price: "611.8", entry: "615 - 618", stop: "623", target: "604", risk: "中等", action: "反弹做空", reason: ["30分钟结构偏弱。", "资金流入不明显。", "反弹到压力位更适合观察。"] },
    "1小时": { direction: "观望", confidence: 57, price: "611.8", entry: "无", stop: "-", target: "-", risk: "中等", action: "等待", reason: ["1小时处于区间下沿。", "继续追空容易遇到反弹。", "AI 暂时等待确认。"] },
    "4小时": { direction: "观望", confidence: 53, price: "611.8", entry: "无", stop: "-", target: "-", risk: "中等", action: "过滤", reason: ["4小时没有趋势。", "盈亏比不足。", "不适合作为优先交易对象。"] },
    "日线": { direction: "观望", confidence: 51, price: "611.8", entry: "无", stop: "-", target: "-", risk: "中等", action: "观望", reason: ["日线横盘。", "方向选择未出现。", "等待大盘带动。"] },
  },
  XRP: {
    "1分钟": { direction: "观望", confidence: 48, price: "0.528", entry: "无", stop: "-", target: "-", risk: "高", action: "过滤", reason: ["短线波动不足。", "缺少有效成交量。", "AI 不建议操作。"] },
    "5分钟": { direction: "观望", confidence: 52, price: "0.528", entry: "无", stop: "-", target: "-", risk: "中高", action: "等待", reason: ["5分钟区间很窄。", "突破前没有交易价值。", "等待放量。"] },
    "15分钟": { direction: "偏多", confidence: 61, price: "0.528", entry: "0.524 - 0.529", stop: "0.519", target: "0.540", risk: "中等", action: "轻仓关注", reason: ["15分钟低点小幅抬高。", "若大盘继续走强，可能补涨。", "置信度一般，只适合轻仓。"] },
    "30分钟": { direction: "观望", confidence: 56, price: "0.528", entry: "无", stop: "-", target: "-", risk: "中等", action: "等待", reason: ["30分钟还没脱离震荡。", "方向不够明确。", "先看 BTC 是否继续上行。"] },
    "1小时": { direction: "观望", confidence: 55, price: "0.528", entry: "等待 0.535", stop: "-", target: "-", risk: "中等", action: "等突破", reason: ["1小时压力位未突破。", "资金关注度较弱。", "突破后再判断更稳。"] },
    "4小时": { direction: "偏多", confidence: 62, price: "0.528", entry: "0.515 - 0.525", stop: "0.505", target: "0.555", risk: "中等", action: "回踩关注", reason: ["4小时支撑仍有效。", "有补涨空间。", "需要大盘配合。"] },
    "日线": { direction: "观望", confidence: 50, price: "0.528", entry: "无", stop: "-", target: "-", risk: "中等", action: "观望", reason: ["日线趋势不强。", "不是当前优先标的。", "等待更明确方向。"] },
  },
};

function directionClass(direction) {
  if (direction === "偏多") return "long";
  if (direction === "偏空") return "short";
  return "wait";
}

function formatRemainingTime(totalSeconds) {
  const seconds = Math.max(0, totalSeconds);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = seconds % 60;

  if (hours > 0) {
    return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
  }

  return `${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
}

function getRemainingSecondsForTimeframe(timeframe, now = new Date()) {
  const duration = timeframeDurations[timeframe] ?? 60;
  const currentSeconds = Math.floor(now.getTime() / 1000);
  const elapsed = currentSeconds % duration;
  return elapsed === 0 ? duration : duration - elapsed;
}

function useTimeframeCountdown(timeframe) {
  const [remainingSeconds, setRemainingSeconds] = useState(() => getRemainingSecondsForTimeframe(timeframe));

  useEffect(() => {
    const update = () => setRemainingSeconds(getRemainingSecondsForTimeframe(timeframe));
    update();
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, [timeframe]);

  return formatRemainingTime(remainingSeconds);
}

function normalizeApiSignal(payload) {
  return {
    ...payload,
    reason: payload.reasons ?? payload.reason ?? [],
    funding_rate: payload.funding_rate ?? "-",
    open_interest: payload.open_interest ?? "-",
    volume_24h: payload.volume_24h ?? "-",
    news_context: payload.news_context ?? "暂无事件输入",
    bull_case: payload.bull_case ?? "",
    bear_case: payload.bear_case ?? "",
    final_verdict: payload.final_verdict ?? "",
    auditor_case: payload.auditor_case ?? "",
    reference_sources: payload.reference_sources ?? [],
    wrong_way_plan: payload.wrong_way_plan ?? null,
    order_plan: payload.order_plan ?? null,
    market_brief: payload.market_brief ?? null,
  };
}

function profileLabel(profileId) {
  return profiles.find((profile) => profile.id === profileId)?.label ?? profileId ?? "Rui";
}

function formatNewsContextForDisplay(text) {
  if (!text || text === "暂无事件输入") return "暂无事件输入";

  return text
    .replaceAll("bullish:", "偏多：")
    .replaceAll("bearish:", "偏空：")
    .replaceAll("neutral:", "中性：");
}

function extractNumericValues(text) {
  if (!text || text === "-" || text === "无") return [];
  const matches = text.match(/[\d,.]+/g);
  if (!matches) return [];
  return matches
    .map((item) => Number.parseFloat(item.replaceAll(",", "")))
    .filter((value) => Number.isFinite(value));
}

function estimateEntryPrice(entryText, currentPriceText) {
  const entryValues = extractNumericValues(entryText);
  if (entryValues.length >= 2) return (entryValues[0] + entryValues[1]) / 2;
  if (entryValues.length === 1) return entryValues[0];

  const currentPrice = extractNumericValues(currentPriceText)[0];
  return Number.isFinite(currentPrice) ? currentPrice : null;
}

function formatUsd(value) {
  if (!Number.isFinite(value)) return "-";
  if (Math.abs(value) >= 1000) return value.toLocaleString("zh-CN", { maximumFractionDigits: 0 });
  if (Math.abs(value) >= 100) return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (Math.abs(value) >= 1) return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 3 });
  return value.toLocaleString("zh-CN", { minimumFractionDigits: 4, maximumFractionDigits: 5 });
}

function formatMoney(value) {
  if (!Number.isFinite(value)) return "-";
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  return `${sign}$${Math.abs(value).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function formatCompactUsd(value) {
  if (!Number.isFinite(value)) return "-";
  const absValue = Math.abs(value);
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  if (absValue >= 1_000_000_000) return `${sign}$${(absValue / 1_000_000_000).toFixed(2)}B`;
  if (absValue >= 1_000_000) return `${sign}$${(absValue / 1_000_000).toFixed(2)}M`;
  if (absValue >= 1_000) return `${sign}$${(absValue / 1_000).toFixed(1)}K`;
  return `${sign}$${absValue.toLocaleString("zh-CN", { maximumFractionDigits: 0 })}`;
}

function toFiniteNumber(value) {
  if (value === null || value === undefined || value === "") return Number.NaN;
  const number = Number(value);
  return Number.isFinite(number) ? number : Number.NaN;
}

function formatSignedNumber(value, digits = 2) {
  if (!Number.isFinite(value)) return "-";
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  return `${sign}${Math.abs(value).toFixed(digits)}`;
}

function formatFundingRateValue(value) {
  if (!Number.isFinite(value)) return "-";
  return `${(value * 100).toFixed(4)}%`;
}

function sideText(side) {
  if (side === "long") return "开多";
  if (side === "short") return "开空";
  return side || "-";
}

function formatPercent(value) {
  if (!Number.isFinite(value)) return "-";
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  return `${sign}${Math.abs(value).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
}

function formatHistoryPrice(value, fallback = "未设置") {
  const number = toFiniteNumber(value);
  if (!Number.isFinite(number)) return fallback;
  return formatUsd(number);
}

function formatHistoryTime(value) {
  if (!value) return "时间待补";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "时间待补";
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${month}/${day} ${hours}:${minutes}`;
}

function historyDirectionLabel(item) {
  if (item.signal_direction === "偏多" || item.signal_direction === "偏空") return item.signal_direction;
  return "未开";
}

function historyResultLabel(item) {
  if (item.outcome === "未开方向" || item.signal_direction === "观望") return "未开方向";
  if (item.outcome === "已到止盈") return "赚";
  if (item.outcome === "已到止损") return "亏";
  return item.outcome || "进行中";
}

function historyPnlLabel(item) {
  if (item.outcome === "未开方向" || item.signal_direction === "观望") return "未开";
  if (!Number.isFinite(item.current_pnl_usd_100)) return "待评估";
  return formatMoney(item.current_pnl_usd_100);
}

function historyPnlClass(item) {
  if (item.current_pnl_usd_100 > 0) return "profitText";
  if (item.current_pnl_usd_100 < 0) return "lossText";
  return "";
}

function historyEntryPriceLabel(item) {
  if (item.outcome === "未开方向" || item.signal_direction === "观望") return "未触发";
  return formatHistoryPrice(item.entry_price ?? item.signal_price, "待补");
}

function historyEntryRangeLabel(item) {
  const low = toFiniteNumber(item.entry_low);
  const high = toFiniteNumber(item.entry_high);
  if (Number.isFinite(low) && Number.isFinite(high)) {
    if (Math.abs(low - high) < Number.EPSILON) return formatUsd(low);
    return `${formatUsd(low)} - ${formatUsd(high)}`;
  }
  return historyEntryPriceLabel(item);
}

function historyStopLossLabel(item) {
  if (item.outcome === "未开方向" || item.signal_direction === "观望") return "未设置";
  return formatHistoryPrice(item.stop_loss, "待补");
}

function historyTakeProfitLabel(item) {
  if (item.outcome === "未开方向" || item.signal_direction === "观望") return "未设置";
  return formatHistoryPrice(item.take_profit, "待补");
}

function parsePercentText(text) {
  if (!text || text === "-") return null;
  const value = Number.parseFloat(String(text).replace("%", ""));
  return Number.isFinite(value) ? value : null;
}

function fundingRateDirectionText(fundingRateText) {
  const rate = parsePercentText(fundingRateText);
  if (rate == null) return "暂未拿到费率方向";
  if (rate > 0) return "多头付给空头";
  if (rate < 0) return "空头付给多头";
  return "多空暂不互付";
}

function fundingPayerLabel(payer) {
  if (payer === "longs_pay_shorts") return "多头付空头";
  if (payer === "shorts_pay_longs") return "空头付多头";
  if (payer === "none") return "暂不互付";
  return "";
}

function flowBiasLabel(value, positiveLabel = "偏买", negativeLabel = "偏卖") {
  if (!Number.isFinite(value)) return "无数据";
  if (value > 0.18) return positiveLabel;
  if (value < -0.18) return negativeLabel;
  return "均衡";
}

function parseSingleNumber(text) {
  return extractNumericValues(text)[0] ?? null;
}

function buildMockCandles(signal, timeframe) {
  const basePrice = estimateEntryPrice(signal.entry, signal.price) ?? extractNumericValues(signal.price)[0] ?? 100;
  const direction = signal.direction === "偏多" ? 1 : signal.direction === "偏空" ? -1 : 0;
  const step = timeframeDurations[timeframe] ?? 300;
  const candles = [];
  let current = basePrice * (1 - direction * 0.012);

  for (let index = 0; index < 40; index += 1) {
    const wave = Math.sin(index / 3) * basePrice * 0.0025;
    const drift = direction * basePrice * 0.0018;
    const open = current;
    const close = current + drift + wave;
    const high = Math.max(open, close) + basePrice * 0.003;
    const low = Math.min(open, close) - basePrice * 0.003;
    candles.push({
      time: Math.floor(Date.now() / 1000) - step * (40 - index),
      open: Number(open.toFixed(5)),
      high: Number(high.toFixed(5)),
      low: Number(low.toFixed(5)),
      close: Number(close.toFixed(5)),
    });
    current = close;
  }

  return candles;
}

function computeSimulation(signal, capital, leverage) {
  const entry = estimateEntryPrice(signal.entry, signal.price);
  const target = extractNumericValues(signal.target)[0];
  const stop = extractNumericValues(signal.stop)[0];
  const current = extractNumericValues(signal.price)[0];

  if (!entry || !target || !stop || signal.direction === "观望") {
    return null;
  }

  const side = signal.direction === "偏多" ? "long" : "short";
  const positionValue = capital * leverage;
  const quantity = positionValue / entry;

  const targetMove = side === "long" ? (target - entry) / entry : (entry - target) / entry;
  const stopMove = side === "long" ? (stop - entry) / entry : (entry - stop) / entry;
  const floatingMove = side === "long" ? (current - entry) / entry : (entry - current) / entry;

  const targetPnl = positionValue * targetMove;
  const stopPnl = positionValue * stopMove;
  const floatingPnl = positionValue * floatingMove;
  const riskReward = stopPnl !== 0 ? Math.abs(targetPnl / stopPnl) : null;

  return {
    entry,
    target,
    stop,
    quantity,
    positionValue,
    targetPnl,
    stopPnl,
    floatingPnl,
    targetReturn: targetMove * 100,
    stopReturn: stopMove * 100,
    riskReward,
  };
}

function buildAiHelpSummary(signal, amount, leverage, quantity) {
  const currentPrice = parseSingleNumber(signal.price);
  const stopPrice = parseSingleNumber(signal.stop);
  const targetPrice = parseSingleNumber(signal.target);

  if (!currentPrice) {
    return null;
  }

  const coinValue = quantity * currentPrice;
  const leveragedValue = amount * leverage;
  const stopPnl = stopPrice ? (signal.direction === "偏空" ? (currentPrice - stopPrice) * quantity : (stopPrice - currentPrice) * quantity) : null;
  const targetPnl = targetPrice ? (signal.direction === "偏空" ? (currentPrice - targetPrice) * quantity : (targetPrice - currentPrice) * quantity) : null;

  const reasons = [
    `当前实时价约 ${formatUsd(currentPrice)}，你输入的 ${formatUsd(quantity)} 币约合 ${formatMoney(coinValue)}。`,
    `按 ${amount} USD 和 ${leverage}x 杠杆估算，名义仓位约 ${formatMoney(leveragedValue)}。`,
    signal.final_verdict ? `当前系统裁决：${signal.final_verdict}。` : `当前系统建议动作：${signal.action}。`,
  ];

  if (signal.wrong_way_plan?.notes?.length) {
    reasons.push(signal.wrong_way_plan.notes.join("，"));
  }

  return {
    currentPrice,
    coinValue,
    leveragedValue,
    stopPnl,
    targetPnl,
    reasons,
  };
}

function Header({ apiState }) {
  return (
    <header className="topbar">
      <div className="topbarBrand">
        <div className="brandCube">AI</div>
        <div>
          <strong>合约方向预警台</strong>
          <span>主流币周期判断系统</span>
        </div>
      </div>
      <div className={`systemChip ${apiState}`}>
        <span className="dot" />
        <span>
          {apiState === "connected" && "实时行情接入中"}
          {apiState === "loading" && "正在更新判断"}
          {apiState === "fallback" && "当前使用本地兜底数据"}
          {apiState === "idle" && "等待首次请求"}
        </span>
      </div>
    </header>
  );
}

function Hero({ selectedCoin, selectedTimeframe, signal, remainingTime }) {
  return (
    <section className="heroStage">
      <div className="heroCopy">
        <p className="eyebrow">不是交易所，是你的 AI 方向筛选台</p>
        <h1>先判断方向，再决定要不要盯盘。</h1>
        <p className="heroText">
          页面只保留真正该看的信息：当前币种、当前周期、AI 方向、合约热度、风险位，以及这根周期还剩多少时间。
        </p>
        <div className="heroRibbon">
          <div>
            <span>当前选择</span>
            <strong>{selectedCoin} · {selectedTimeframe}</strong>
          </div>
          <div>
            <span>本周期剩余</span>
            <strong>{remainingTime}</strong>
          </div>
          <div>
            <span>AI 结论</span>
            <strong className={directionClass(signal.direction)}>{signal.direction} {signal.confidence}%</strong>
          </div>
        </div>
      </div>
      <aside className="heroSignal">
        <span className="signalLabel">当前主判断</span>
        <div className={`signalDirection ${directionClass(signal.direction)}`}>{signal.direction}</div>
        <strong>{selectedCoin}USDT</strong>
        <p>当前价 {signal.price}</p>
        <div className="heroMiniStats">
          <div>
            <span>建议动作</span>
            <b>{signal.action}</b>
          </div>
          <div>
            <span>风险</span>
            <b>{signal.risk}</b>
          </div>
          <div>
            <span>资金费率</span>
            <b>{signal.funding_rate ?? "-"}</b>
          </div>
        </div>
      </aside>
    </section>
  );
}

function Selector({ selectedCoin, setSelectedCoin, selectedTimeframe, setSelectedTimeframe, selectedProfile, setSelectedProfile }) {
  return (
    <section className="selectionDeck">
      <div className="selectorBlock">
        <div className="selectorHeader">
          <p className="eyebrow">本地配置</p>
          <h2 className="selectorHeading">使用者</h2>
        </div>
        <div className="segmentWrap profileWrap">
          {profiles.map((profile) => (
            <button
              key={profile.id}
              className={profile.id === selectedProfile ? "active" : ""}
              onClick={() => setSelectedProfile(profile.id)}
            >
              {profile.label}
            </button>
          ))}
        </div>
      </div>
      <div className="selectorBlock">
        <div className="selectorHeader">
          <p className="eyebrow">步骤一</p>
          <h2 className="selectorHeading">币种</h2>
        </div>
        <div className="segmentWrap">
          {coins.map((coin) => (
            <button key={coin} className={coin === selectedCoin ? "active" : ""} onClick={() => setSelectedCoin(coin)}>
              {coin}
            </button>
          ))}
        </div>
      </div>
      <div className="selectorBlock">
        <div className="selectorHeader">
          <p className="eyebrow">步骤二</p>
          <h2 className="selectorHeading">周期</h2>
        </div>
        <div className="segmentWrap timeframeWrap">
          {timeframes.map((timeframe) => (
            <button
              key={timeframe}
              className={timeframe === selectedTimeframe ? "active" : ""}
              onClick={() => setSelectedTimeframe(timeframe)}
            >
              {timeframe}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

function formatHitRateLabel(items) {
  if (!items.length) return "暂无历史";
  const settled = items.filter((item) => item.settlement_state === "已结算");
  if (!settled.length) return "待结算";
  const hits = settled.filter((item) => item.outcome === "已到止盈").length;
  return `${((hits / settled.length) * 100).toFixed(0)}% 命中率`;
}

function TimeframeHitRate({ label, sampleCount }) {
  return (
    <div className="timeframeHitRate">
      <span>历史命中率</span>
      <strong>{label}</strong>
      <em>{sampleCount > 0 ? `${sampleCount} 条样本` : "按当前币种与周期统计"}</em>
    </div>
  );
}

function reviewStatusClass(status) {
  if (status === "优先复盘") return "reviewHigh";
  if (status === "谨慎使用") return "reviewMedium";
  return "reviewLow";
}

function normalizeReferenceSource(source) {
  if (!source) {
    return { title: "未命名来源", detail: "", status: "未分类" };
  }

  if (source.startsWith("SP参考逻辑：TradingAgents")) {
    return { title: "多角色汇总", detail: "TradingAgents 思路，当前为自研 bull / bear / adjudicator / auditor 角色链，未直接调用该仓库。", status: "架构参考" };
  }
  if (source.startsWith("SP参考逻辑：Agency Agents")) {
    return { title: "多空辩论", detail: "Agency Agents 思路，当前为自研多空辩论与风控否决流程，未直接调用该仓库。", status: "架构参考" };
  }
  if (source.startsWith("SP参考逻辑：OpenBB")) {
    return { title: "多源整合", detail: "OpenBB 式市场整合思路；当前真实接入为 OKX 行情、合约指标、新闻与 Binance 参照，OpenBB 本体待评估。", status: "部分接入" };
  }
  if (source.startsWith("SP参考逻辑：Binance Collector")) {
    return { title: "跨所参照", detail: source.replace("SP参考逻辑：Binance Collector 式跨交易所参照：", ""), status: "已接入" };
  }
  if (source.startsWith("SP参考逻辑：Polymarket Assistant")) {
    return { title: "指标整理", detail: "Polymarket Assistant 的指标整理思路；当前由自研代码整理 OKX 盘口、资金费率、持仓和成交额，未直接调用该仓库。", status: "架构参考" };
  }
  if (source.startsWith("SP参考来源：CoinDesk")) {
    return { title: "行业新闻", detail: "CoinDesk RSS 资讯输入", status: "已接入" };
  }
  if (source.startsWith("当前事件摘要：")) {
    return { title: "当前事件", detail: formatNewsContextForDisplay(source.replace("当前事件摘要：", "")), status: "已接入" };
  }
  if (source.startsWith("SP延伸能力：历史教训库 / 判断库：")) {
    return { title: "判断库提醒", detail: source.replace("SP延伸能力：历史教训库 / 判断库：", ""), status: "已接入" };
  }

  const parts = source.split("：");
  if (parts.length >= 2) {
    return { title: parts[0], detail: parts.slice(1).join("："), status: "已接入" };
  }

  return { title: source, detail: "", status: "未分类" };
}

function ReferenceSourcesPanel({ sources, lessons }) {
  const [expanded, setExpanded] = useState(false);
  const sourceList = sources ?? [];
  const lessonList = lessons ?? [];
  const normalizedSources = sourceList.map(normalizeReferenceSource);
  const visibleSources = expanded ? normalizedSources : normalizedSources.slice(0, 6);

  if (!sourceList.length && !lessonList.length) {
    return null;
  }

  return (
    <section className="panel referencePanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">AI 参考来源</p>
          <h2>这次判断参考了哪些数据</h2>
        </div>
        {sourceList.length > 6 ? (
          <button className="sourceToggle" onClick={() => setExpanded((value) => !value)}>
            {expanded ? "收起" : `展开 ${sourceList.length} 项`}
          </button>
        ) : null}
      </div>

      {sourceList.length ? (
        <>
          <div className="referenceSourceList">
            {visibleSources.map((source) => (
              <article
                key={`${source.title}-${source.detail}`}
                className="referenceSourceCard"
                data-fulltext={source.detail ? `${source.title}：${source.detail}` : source.title}
                title={source.detail ? `${source.title}：${source.detail}` : source.title}
              >
                <div className="referenceSourceTop">
                  <strong>{source.title}</strong>
                  <em>{source.status}</em>
                </div>
                {source.detail ? <span>{source.detail}</span> : null}
              </article>
            ))}
          </div>
          <p className="referenceHint">这里只保留来源索引。长内容会折叠，鼠标悬停可查看全文，后面继续加知识库也不容易挤爆页面。</p>
        </>
      ) : null}

      {lessonList.length ? (
        <div className="referenceLessons">
          <div className="referenceLessonsHeader">
            <span>判断库提醒</span>
            <strong>这个币种和周期最近要注意什么</strong>
          </div>
          <div className="lessonCardList">
            {lessonList.map((lesson) => (
              <article className="lessonCard" key={`${lesson.coin}-${lesson.timeframe}-${lesson.signal_direction}`}>
                <div className="lessonCardTop">
                  <span className={`lessonStatus ${reviewStatusClass(lesson.review_status)}`}>{lesson.review_status}</span>
                  <b>{lesson.signal_direction}</b>
                  <em>{lesson.hit_rate}% 命中</em>
                </div>
                <p title={lesson.lesson}>{lesson.lesson}</p>
                <small title={lesson.action_hint}>{lesson.action_hint}</small>
              </article>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}

function MarketChart({ candles, signal, selectedCoin, selectedTimeframe, candleState }) {
  const containerRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || candles.length === 0) return undefined;

    const chart = createChart(containerRef.current, {
      height: 320,
      layout: {
        background: { type: ColorType.Solid, color: "#f6f1e8" },
        textColor: "#49556a",
        fontFamily: "'PingFang SC', 'Microsoft YaHei', 'Segoe UI', sans-serif",
      },
      grid: {
        vertLines: { color: "rgba(73, 85, 106, 0.08)" },
        horzLines: { color: "rgba(73, 85, 106, 0.08)" },
      },
      rightPriceScale: {
        borderColor: "rgba(28, 39, 56, 0.14)",
      },
      timeScale: {
        borderColor: "rgba(28, 39, 56, 0.14)",
        timeVisible: true,
        secondsVisible: selectedTimeframe === "1分钟" || selectedTimeframe === "5分钟",
      },
      crosshair: {
        vertLine: { color: "rgba(217, 146, 18, 0.35)" },
        horzLine: { color: "rgba(217, 146, 18, 0.35)" },
      },
    });

    const series = chart.addSeries(CandlestickSeries, {
      upColor: "#129a6e",
      downColor: "#d4585e",
      borderVisible: false,
      wickUpColor: "#129a6e",
      wickDownColor: "#d4585e",
    });

    series.setData(candles);
    chart.timeScale().fitContent();

    const resize = () => {
      if (!containerRef.current) return;
      chart.applyOptions({ width: containerRef.current.clientWidth });
    };

    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(containerRef.current);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [candles, selectedTimeframe]);

  return (
    <section className="panel chartPanel">
      <div className="panelHeader">
        <div>
          <p className="eyebrow">价格结构</p>
          <h2>{selectedCoin} · {selectedTimeframe} AI 观察区</h2>
        </div>
        <span className={`panelTag ${candleState}`}>{candleState === "connected" ? "实时图表" : "兜底图表"}</span>
      </div>
      <div className="chartMeta">
        <div><span>入场区间</span><strong>{signal.entry}</strong></div>
        <div><span>止盈</span><strong>{signal.target}</strong></div>
        <div><span>止损</span><strong>{signal.stop}</strong></div>
      </div>
      <div className="chartCanvas" ref={containerRef} />
    </section>
  );
}

function DecisionPanel({ selectedCoin, selectedTimeframe, selectedProfile, signal, remainingTime, onOpenChart, onSimulationSaved }) {
  const orderPlan = signal.order_plan;
  const [simulationState, setSimulationState] = useState("idle");
  const [simulationMessage, setSimulationMessage] = useState("");
  const firstTarget = orderPlan?.take_profit_plan?.[0];
  const secondTarget = orderPlan?.take_profit_plan?.[1];
  const sideLabel = orderPlan?.side === "long" ? "开多" : orderPlan?.side === "short" ? "开空" : "不做";
  const canSimulate = orderPlan?.permission && orderPlan.permission !== "blocked" && orderPlan?.position;
  const orderPlanReasons = Array.isArray(orderPlan?.reasons) ? orderPlan.reasons.slice(0, 3) : [];
  const permissionLabels = {
    blocked: "禁开",
    trial: "试单",
    standard: "标准单",
    strong: "强信号",
  };
  const apiTimeframe = timeframeApiKeys[selectedTimeframe];

  useEffect(() => {
    setSimulationState("idle");
    setSimulationMessage("");
  }, [selectedCoin, selectedTimeframe, selectedProfile, orderPlan?.permission, orderPlan?.side]);

  function createSimulationFromSignal() {
    if (!canSimulate || simulationState === "saving") return;
    setSimulationState("saving");
    setSimulationMessage("");
    fetch("http://127.0.0.1:8000/api/positions/simulate-from-signal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ coin: selectedCoin, timeframe: apiTimeframe, profile: selectedProfile }),
    })
      .then((response) => {
        if (!response.ok) throw new Error("Simulation request failed");
        return response.json();
      })
      .then((payload) => {
        setSimulationState("saved");
        setSimulationMessage(`已加入模拟仓位 #${payload.id}`);
        onSimulationSaved?.();
      })
      .catch(() => {
        setSimulationState("error");
        setSimulationMessage("当前计划暂时无法加入模拟");
      });
  }

  return (
    <section className="panel decisionPanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">AI 最终结论</p>
          <div className="decisionHeadingRow">
            <h2>{selectedCoin} · {selectedTimeframe}</h2>
            <span className={`decisionSpotPrice ${directionClass(signal.direction)}`}>
              <small>实时价</small>
              <strong>{signal.price}</strong>
            </span>
          </div>
        </div>
        <div className="decisionActions">
          <button className="chartTrigger" onClick={onOpenChart}>查看K线</button>
          <span className={`directionBadge ${directionClass(signal.direction)}`}>{signal.direction}</span>
        </div>
      </div>

      <div className="countdownAlert" aria-label="本周期剩余时间">
        <span>本周期剩余</span>
        <strong>{remainingTime}</strong>
      </div>

      <div className="confidenceBand">
        <div className="confidenceTop">
          <span>置信度</span>
          <strong>{signal.confidence}%</strong>
        </div>
        <div className="scoreBar">
          <span style={{ width: `${signal.confidence}%` }} />
        </div>
      </div>

      <div className="recommendationGrid">
        <div className="primary">
          <span>建议开仓区间</span>
          <strong>{signal.entry}</strong>
        </div>
        <div>
          <span>建议止损</span>
          <strong>{signal.stop}</strong>
        </div>
        <div>
          <span>建议止盈</span>
          <strong>{signal.target}</strong>
        </div>
      </div>

      <div className="metricGrid">
        <div><span>建议动作</span><strong>{signal.action}</strong></div>
        <div><span>风险级别</span><strong>{signal.risk}</strong></div>
        <div><span>最终裁决</span><strong>{signal.final_verdict || "等待策略裁决"}</strong></div>
        <div><span>资金费率</span><strong>{signal.funding_rate ?? "-"}</strong></div>
        <div><span>持仓量</span><strong>{signal.open_interest ?? "-"}</strong></div>
        <div><span>24H 成交额</span><strong>{signal.volume_24h ?? "-"}</strong></div>
      </div>

      {orderPlan && (
        <div className="orderPlanBox">
          <div className="orderPlanHeader">
            <span>轻量开单计划 · {profileLabel(orderPlan.profile_id)} · {orderPlan.live_enabled ? "可实盘" : "模拟"}</span>
            <strong>{sideLabel} · {permissionLabels[orderPlan.permission] ?? orderPlan.permission}</strong>
          </div>
          <div className="metricGrid compact">
            <div><span>风险 / 机会</span><strong>{orderPlan.risk_score} / {orderPlan.opportunity_score}</strong></div>
            <div><span>建议名义仓位</span><strong>{orderPlan.position ? `$${orderPlan.position.notional_usd}` : "-"}</strong></div>
            <div><span>保证金</span><strong>{orderPlan.position ? `$${orderPlan.position.margin_usd}` : "-"}</strong></div>
            <div><span>最大亏损</span><strong>{orderPlan.position ? `$${orderPlan.position.max_loss_usd}` : "-"}</strong></div>
            <div><span>计划止损</span><strong>{orderPlan.stop_loss ?? "-"}</strong></div>
            <div><span>分批止盈</span><strong>{firstTarget ? `${firstTarget.price}` : "-"}{secondTarget ? ` / ${secondTarget.price}` : ""}</strong></div>
          </div>
          {orderPlanReasons.length > 0 && (
            <ul className="orderPlanReasons" aria-label="开单计划理由">
              {orderPlanReasons.map((reason, index) => (
                <li key={`${reason}-${index}`} title={reason}>
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <strong>{reason}</strong>
                </li>
              ))}
            </ul>
          )}
          <div className="orderPlanActions">
            <button
              className="simulateSignalButton"
              disabled={!canSimulate || simulationState === "saving"}
              onClick={createSimulationFromSignal}
            >
              {simulationState === "saving" ? "写入中" : "加入模拟"}
            </button>
            <span className={`simulateStatus ${simulationState}`}>
              {simulationMessage || (canSimulate ? "只创建模拟仓位，不会实盘下单" : "当前风险许可未通过，暂不模拟开单")}
            </span>
          </div>
        </div>
      )}
    </section>
  );
}

function MarketPulsePanel({ signal }) {
  const brief = signal.market_brief ?? {};
  const fundingRate = toFiniteNumber(brief.funding_rate);
  const okxImbalance = toFiniteNumber(brief.okx_order_book_imbalance);
  const binanceImbalance = toFiniteNumber(brief.binance_order_book_imbalance);
  const orderFlowImbalance = toFiniteNumber(brief.order_flow_imbalance);
  const liquidationPressure = toFiniteNumber(brief.liquidation_pressure);
  const longAccount = toFiniteNumber(brief.long_account);
  const shortAccount = toFiniteNumber(brief.short_account);
  const largeTradeCount = toFiniteNumber(brief.large_trade_count);
  const activeBuy = toFiniteNumber(brief.active_buy_notional_usd);
  const activeSell = toFiniteNumber(brief.active_sell_notional_usd);
  const largeBuy = toFiniteNumber(brief.large_buy_notional_usd);
  const largeSell = toFiniteNumber(brief.large_sell_notional_usd);
  const longLiquidation = toFiniteNumber(brief.long_liquidation_usd);
  const shortLiquidation = toFiniteNumber(brief.short_liquidation_usd);

  return (
    <section className="panel marketPulsePanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">实时数据脉冲</p>
          <h2>订单流 / 强平 / 资金方向</h2>
        </div>
        <span className="panelTag accent">Binance + OKX</span>
      </div>

      <div className="pulseGrid">
        <article>
          <span>资金费率</span>
          <strong>{Number.isFinite(fundingRate) ? formatFundingRateValue(fundingRate) : signal.funding_rate || "-"}</strong>
          <em>{fundingPayerLabel(brief.funding_payer) || fundingRateDirectionText(signal.funding_rate)}</em>
        </article>
        <article>
          <span>盘口失衡</span>
          <strong>OKX {formatSignedNumber(okxImbalance)}</strong>
          <em>Binance {formatSignedNumber(binanceImbalance)} · {flowBiasLabel(binanceImbalance, "买盘厚", "卖盘厚")}</em>
        </article>
        <article>
          <span>多空账户</span>
          <strong>{Number.isFinite(toFiniteNumber(brief.long_short_ratio)) ? toFiniteNumber(brief.long_short_ratio).toFixed(2) : "-"}</strong>
          <em>
            多 {Number.isFinite(longAccount) ? `${(longAccount * 100).toFixed(1)}%` : "-"} / 空{" "}
            {Number.isFinite(shortAccount) ? `${(shortAccount * 100).toFixed(1)}%` : "-"}
          </em>
        </article>
        <article>
          <span>主动成交</span>
          <strong>{flowBiasLabel(orderFlowImbalance, "主买占优", "主卖占优")}</strong>
          <em>买 {formatCompactUsd(activeBuy)} / 卖 {formatCompactUsd(activeSell)}</em>
        </article>
        <article>
          <span>大单方向</span>
          <strong>{Number.isFinite(largeTradeCount) ? `${largeTradeCount} 笔` : "-"}</strong>
          <em>买 {formatCompactUsd(largeBuy)} / 卖 {formatCompactUsd(largeSell)}</em>
        </article>
        <article>
          <span>强平压力</span>
          <strong>{flowBiasLabel(liquidationPressure, "空头被挤", "多头被打")}</strong>
          <em>多爆 {formatCompactUsd(longLiquidation)} / 空爆 {formatCompactUsd(shortLiquidation)}</em>
        </article>
      </div>
    </section>
  );
}

function SimulatorPanel({ signal, capital, setCapital, leverage, setLeverage }) {
  const simulation = useMemo(() => computeSimulation(signal, capital, leverage), [signal, capital, leverage]);

  return (
    <section className="panel simulatorPanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">本金模拟</p>
          <h2>X 本金开仓预计窗口</h2>
        </div>
        <span className="panelTag accent">预估</span>
      </div>

      <div className="capitalPicker">
        {capitalPresets.map((value) => (
          <button
            key={value}
            className={capital === value ? "active" : ""}
            onClick={() => setCapital(value)}
          >
            ${value}
          </button>
        ))}
      </div>

      <div className="simulatorForm">
        <label>
          <span>本金 X</span>
          <input
            type="number"
            min="10"
            step="10"
            value={capital}
            onChange={(event) => setCapital(Math.max(10, Number(event.target.value) || 10))}
          />
        </label>
        <label>
          <span>杠杆</span>
          <input
            type="number"
            min="1"
            max="50"
            step="1"
            value={leverage}
            onChange={(event) => setLeverage(Math.min(50, Math.max(1, Number(event.target.value) || 1)))}
          />
        </label>
      </div>

      {simulation ? (
        <>
          <div className="simulationLead">
            <div>
              <span>预估仓位价值</span>
              <strong>${simulation.positionValue.toLocaleString("zh-CN", { maximumFractionDigits: 0 })}</strong>
            </div>
            <div>
              <span>约持仓数量</span>
              <strong>{formatUsd(simulation.quantity)}</strong>
            </div>
          </div>

          <div className="simulationGrid">
            <div className="positive">
              <span>到达止盈</span>
              <strong>{formatMoney(simulation.targetPnl)}</strong>
              <b>{simulation.targetReturn.toFixed(2)}%</b>
            </div>
            <div className="negative">
              <span>触发止损</span>
              <strong>{formatMoney(simulation.stopPnl)}</strong>
              <b>{simulation.stopReturn.toFixed(2)}%</b>
            </div>
            <div>
              <span>当前浮动</span>
              <strong>{formatMoney(simulation.floatingPnl)}</strong>
              <b>{simulation.riskReward ? `盈亏比 ${simulation.riskReward.toFixed(2)}` : "-"}</b>
            </div>
          </div>
        </>
      ) : (
        <div className="simulationEmpty">
          当前判断更偏向观望或缺少完整止盈止损，暂不生成模拟盈亏。
        </div>
      )}
    </section>
  );
}

function SimulatedPositionsPanel({ positions, state, selectedProfile }) {
  const visiblePositions = positions.slice(0, 5);

  return (
    <section className="panel simulatedPositionsPanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">模拟仓位</p>
          <h2>{profileLabel(selectedProfile)} 的纸面持仓</h2>
        </div>
        <span className={`panelTag ${state}`}>{state === "connected" ? `${visiblePositions.length} 单` : "同步中"}</span>
      </div>

      {state === "loading" && <div className="simulationEmpty compact">正在读取当前用户的模拟仓位...</div>}
      {state === "fallback" && <div className="simulationEmpty compact">模拟仓位接口暂时不可用。</div>}
      {state === "connected" && visiblePositions.length === 0 && (
        <div className="simulationEmpty compact">当前用户还没有模拟仓位。只有风险许可通过的信号，才会写入这里。</div>
      )}

      {visiblePositions.length > 0 && (
        <div className="simPositionList">
          {visiblePositions.map((position) => (
            <article className="simPositionItem" key={position.position_id}>
              <div className="simPositionTop">
                <strong>{position.coin} · {sideText(position.side)}</strong>
                <span className={position.pnl_usd > 0 ? "profitText" : position.pnl_usd < 0 ? "lossText" : ""}>
                  {formatMoney(position.pnl_usd)}
                </span>
              </div>
              <div className="simPositionGrid">
                <div><small>入场</small><b>{formatUsd(position.entry_price)}</b></div>
                <div><small>当前</small><b>{formatHistoryPrice(position.current_price, "待同步")}</b></div>
                <div><small>止盈</small><b className="profitText">{formatUsd(position.take_profit)}</b></div>
                <div><small>止损</small><b className="lossText">{formatUsd(position.stop_loss)}</b></div>
              </div>
	              <div className="simPositionFoot">
	                <span>{position.leverage}x · 本金 {formatMoney(position.capital)}</span>
	                <b>{position.status}{Number.isFinite(position.pnl_pct) ? ` · ${formatPercent(position.pnl_pct)}` : ""}</b>
	              </div>
	              <p className="simPositionReview" title={position.review_note || ""}>
	                {position.review_note || "暂无开单复盘备注"}
	              </p>
	            </article>
	          ))}
        </div>
      )}
    </section>
  );
}

function WrongDirectionTool({ signal, defaultCapital, defaultLeverage }) {
  const [enabled, setEnabled] = useState(false);
  const [amount, setAmount] = useState(defaultCapital);
  const [leverage, setLeverage] = useState(defaultLeverage);
  const [quantity, setQuantity] = useState(1);

  const plan = signal.wrong_way_plan;
  const hasPlan = enabled && plan;
  const aiHelp = useMemo(
    () => buildAiHelpSummary(signal, amount, leverage, quantity),
    [signal, amount, leverage, quantity],
  );

  return (
    <section className="panel wrongToolPanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">AI求助</p>
          <h2>这单不对劲时，再让 AI 帮你拆</h2>
        </div>
        <button className={`wrongToolToggle ${enabled ? "active" : ""}`} onClick={() => setEnabled((value) => !value)}>
          {enabled ? "关闭求助" : "启动求助"}
        </button>
      </div>

      <div className="simulatorForm wrongToolForm">
        <label>
          <span>开单金额（USD）</span>
          <input
            type="number"
            min="10"
            step="10"
            value={amount}
            onChange={(event) => setAmount(Math.max(10, Number(event.target.value) || 10))}
          />
        </label>
        <label>
          <span>杠杆（倍）</span>
          <input
            type="number"
            min="1"
            max="50"
            step="1"
            value={leverage}
            onChange={(event) => setLeverage(Math.min(50, Math.max(1, Number(event.target.value) || 1)))}
          />
        </label>
        <label>
          <span>开单数量（币）</span>
          <input
            type="number"
            min="0.001"
            step="0.001"
            value={quantity}
            onChange={(event) => setQuantity(Math.max(0.001, Number(event.target.value) || 0.001))}
          />
          <small className="fieldHint">
            当前价 {signal.price}，按现在输入约合 {aiHelp ? formatMoney(aiHelp.coinValue) : "-"}。
          </small>
        </label>
      </div>

      {!enabled ? (
        <div className="simulationEmpty">
          这个功能默认不参与主判断。只有当你已经开仓、并怀疑这单节奏不对时，再输入 USD 金额、杠杆和币数量后点击启动。
        </div>
      ) : hasPlan ? (
        <div className="wrongWayCard">
          <div className="wrongWayHeader">
            <span>当前 AI 求助结论</span>
            <strong>{plan.action}</strong>
          </div>
          <div className="wrongWayGrid">
            <div><span>最高止损</span><b>{plan.max_stop_loss}</b></div>
            <div><span>处理模式</span><b>{plan.mode}</b></div>
            <div><span>名义仓位</span><b>{aiHelp ? formatMoney(aiHelp.leveragedValue) : "-"}</b></div>
            <div><span>当前币值</span><b>{aiHelp ? formatMoney(aiHelp.coinValue) : "-"}</b></div>
            <div><span>到止损预估</span><b>{aiHelp?.stopPnl != null ? formatMoney(aiHelp.stopPnl) : "-"}</b></div>
            <div><span>到止盈预估</span><b>{aiHelp?.targetPnl != null ? formatMoney(aiHelp.targetPnl) : "-"}</b></div>
          </div>
          <div className="aiHelpReasons">
            <span>这单分析</span>
            <ul>
              {(aiHelp?.reasons ?? []).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </div>
          <ul>
            {(plan.notes ?? []).map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="simulationEmpty">
          当前这笔判断没有生成错方向方案，通常是因为它本身处于观望，或者缺少完整止损位。
        </div>
      )}
    </section>
  );
}

function ReasonPanel({ signal }) {
  const brief = signal.market_brief ?? {};
  const largeTradeCount = toFiniteNumber(brief.large_trade_count);
  const largeBuy = toFiniteNumber(brief.large_buy_notional_usd);
  const largeSell = toFiniteNumber(brief.large_sell_notional_usd);
  const longLiquidation = toFiniteNumber(brief.long_liquidation_usd);
  const shortLiquidation = toFiniteNumber(brief.short_liquidation_usd);

  return (
    <section className="panel reasonPanel">
      <div className="reasonBriefs">
        <article>
          <span>事件背景</span>
          <strong>{formatNewsContextForDisplay(signal.news_context) || "暂无事件输入"}</strong>
        </article>
        <article>
          <span>资金费率</span>
          <strong>{signal.funding_rate || "-"}</strong>
          <em>{fundingRateDirectionText(signal.funding_rate)}</em>
        </article>
        <article>
          <span>大单 / 强平监控</span>
          <strong>{Number.isFinite(largeTradeCount) ? `${largeTradeCount} 笔大单` : "等待数据"}</strong>
          <em>
            大单买 {formatCompactUsd(largeBuy)} / 卖 {formatCompactUsd(largeSell)}；强平多 {formatCompactUsd(longLiquidation)} / 空 {formatCompactUsd(shortLiquidation)}
          </em>
        </article>
      </div>
      <ol className="reasonList">
        {signal.reason.map((item, index) => (
          <li key={item}>
            <span>{String(index + 1).padStart(2, "0")}</span>
            <p>{item}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function AgentDebatePanel({ signal, apiState }) {
  const agents = [
    {
      key: "bull",
      name: "多头智能体",
      status: signal.bull_case ? "已输出" : "等待中",
      text: signal.bull_case || "等待多头智能体输出",
    },
    {
      key: "bear",
      name: "空头智能体",
      status: signal.bear_case ? "已输出" : "等待中",
      text: signal.bear_case || "等待空头智能体输出",
    },
    {
      key: "adjudicator",
      name: "裁决智能体",
      status: signal.final_verdict ? signal.final_verdict : "等待裁决",
      text: signal.final_verdict ? `最终动作：${signal.final_verdict}` : "等待最终裁决角色输出",
    },
    {
      key: "auditor",
      name: "复核智能体",
      status: signal.auditor_case ? "已复核" : "等待复核",
      text: signal.auditor_case || "等待执行前复核智能体输出",
    },
  ];

  return (
    <section className="panel agentPanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">Agent 辩论</p>
          <h2>多空与裁决</h2>
        </div>
        <span className={`agentRuntime ${apiState}`}>{apiState === "connected" ? "实时" : "待连接"}</span>
      </div>
      <div className="agentList">
        {agents.map((agent) => (
          <article className={`agentItem ${agent.key}`} key={agent.key} title={agent.text} tabIndex={0}>
            <div>
              <span>{agent.name}</span>
              <strong>{agent.status}</strong>
            </div>
            <p>{agent.text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}

function HistoryPerformancePanel({ historyState, historyItems, baseCapital, selectedCoin, selectedTimeframe }) {
  const [expandedHistoryId, setExpandedHistoryId] = useState(null);
  const historySummary = useMemo(() => {
    if (!historyItems.length) {
      return {
        total: 0,
        settled: 0,
        targetHits: 0,
        stopHits: 0,
        openSignals: 0,
        settledWinRate: 0,
        longSignals: 0,
        shortSignals: 0,
        waitSignals: 0,
        settledStreakLabel: "暂无已结算样本",
      };
    }

    const settled = historyItems.filter((item) => item.settlement_state === "已结算").length;
    const targetHits = historyItems.filter((item) => item.outcome === "已到止盈").length;
    const stopHits = historyItems.filter((item) => item.outcome === "已到止损").length;
    const openSignals = historyItems.filter((item) => item.outcome === "进行中").length;
    const longSignals = historyItems.filter((item) => item.signal_direction === "偏多").length;
    const shortSignals = historyItems.filter((item) => item.signal_direction === "偏空").length;
    const waitSignals = historyItems.filter((item) => item.signal_direction === "观望").length;
    const settledItems = historyItems.filter((item) => item.settlement_state === "已结算");
    let settledStreakLabel = "暂无已结算样本";

    if (settledItems.length > 0) {
      const firstOutcome = settledItems[0].outcome;
      let streak = 0;
      for (const item of settledItems) {
        if (item.outcome !== firstOutcome) break;
        streak += 1;
      }
      settledStreakLabel = `${firstOutcome} 连续 ${streak} 次`;
    }

    return {
      total: historyItems.length,
      settled,
      targetHits,
      stopHits,
      openSignals,
      settledWinRate: settled ? (targetHits / settled) * 100 : 0,
      longSignals,
      shortSignals,
      waitSignals,
      settledStreakLabel,
    };
  }, [historyItems]);

  if (selectedTimeframe === "1分钟") {
    return (
      <section className="chartHistoryPanel">
        <div className="chartHistoryHeader">
          <div>
            <p className="eyebrow">历史亏盈</p>
            <h3>{selectedCoin} · {selectedTimeframe}</h3>
          </div>
          <span className="panelTag muted">1分钟不进入历史</span>
        </div>
        <p className="chartHistoryEmpty">1分钟节奏过快，这个周期默认不沉淀历史记录。切到 5分钟 以上就会显示按 100 USDT 统计的历史表现。</p>
      </section>
    );
  }

  return (
    <section className="chartHistoryPanel">
      <div className="chartHistoryHeader">
        <div>
          <p className="eyebrow">历史亏盈</p>
          <h3>{selectedCoin} · {selectedTimeframe}</h3>
        </div>
        <span className="panelTag muted">按 {baseCapital} USDT 计算</span>
      </div>

      {historyState === "loading" && <p className="chartHistoryEmpty">正在读取这个币种和周期的历史表现...</p>}
      {historyState === "fallback" && <p className="chartHistoryEmpty">历史接口暂时不可用，稍后会自动刷新。</p>}
      {historyState !== "loading" && historyState !== "fallback" && historyItems.length === 0 && (
        <p className="chartHistoryEmpty">这个币种和周期暂时还没有可展示的历史记录，等 AI 多跑几轮就会慢慢积累起来。</p>
      )}

      {historyItems.length > 0 && (
        <>
          <p className="chartHistoryCaption">以下盈亏都按 {baseCapital} USDT 基准换算，方便直接判断这个周期最近到底稳不稳。</p>
          <div className="chartHistorySummaryGrid">
            <div>
              <span>历史样本</span>
              <b>{historySummary.total} 条</b>
            </div>
            <div>
              <span>已结算</span>
              <b>{historySummary.settled} 条</b>
            </div>
            <div>
              <span>止盈命中</span>
              <b className="profitText">{historySummary.targetHits} 条</b>
            </div>
            <div>
              <span>止损命中</span>
              <b className="lossText">{historySummary.stopHits} 条</b>
            </div>
            <div>
              <span>进行中</span>
              <b>{historySummary.openSignals} 条</b>
            </div>
            <div>
              <span>结算胜率</span>
              <b>{formatPercent(historySummary.settledWinRate)}</b>
            </div>
          </div>
          <div className="chartHistoryInsightBar">
            <span className="insightPill">偏多 {historySummary.longSignals}</span>
            <span className="insightPill">偏空 {historySummary.shortSignals}</span>
            <span className="insightPill">观望 {historySummary.waitSignals}</span>
            <strong>{historySummary.settledStreakLabel}</strong>
          </div>
	          <div className="chartHistoryList">
	            {historyItems.map((item) => {
	              const expanded = expandedHistoryId === item.snapshot_id;
	              const unopened = item.outcome === "未开方向" || item.signal_direction === "观望";
	              if (unopened) {
	                return (
	                  <article className="chartHistoryOrderRow compact" key={item.snapshot_id}>
	                    <div className="chartHistoryOrderMain compact">
	                      <span className="chartHistoryOrderMeta compact">
	                        <b>{formatHistoryTime(item.created_at)}</b>
	                        <em>未开</em>
	                      </span>
	                    </div>
	                  </article>
	                );
	              }

	              return (
	                <article className="chartHistoryOrderRow" key={item.snapshot_id}>
	                  <button
                    className="chartHistoryOrderMain"
                    type="button"
                    onClick={() => setExpandedHistoryId(expanded ? null : item.snapshot_id)}
                    aria-expanded={expanded}
	                  >
	                    <span className="chartHistoryOrderMeta">
	                      <b>{formatHistoryTime(item.created_at)}</b>
	                      <em>{historyDirectionLabel(item)}</em>
	                    </span>
	                    <span className="chartHistoryOrderCell">
	                      <small>开仓价</small>
	                      <b>{historyEntryPriceLabel(item)}</b>
	                    </span>
	                    <span className="chartHistoryOrderCell target">
	                      <small>止盈</small>
	                      <b>{historyTakeProfitLabel(item)}</b>
	                    </span>
	                    <span className="chartHistoryOrderCell stop">
	                      <small>止损</small>
	                      <b>{historyStopLossLabel(item)}</b>
	                    </span>
	                    <span className={`chartHistoryOrderPnl ${historyPnlClass(item)}`}>
	                      <small>当前盈亏</small>
	                      <b>{historyPnlLabel(item)}</b>
	                    </span>
	                    <span className="chartHistoryOrderStatus">
	                      <small>结果</small>
	                      <b>{historyResultLabel(item)}</b>
	                    </span>
	                    <span className="historyDetailToggle">{expanded ? "收起" : "详情"}</span>
	                  </button>
	                  {expanded && (
	                    <div className="chartHistoryOrderDetail">
	                      <div>
	                        <span>入场区间</span>
	                        <b>{historyEntryRangeLabel(item)}</b>
	                      </div>
	                      <div>
	                        <span>当前参考价</span>
	                        <b>{formatHistoryPrice(item.reference_price, "待同步")}</b>
	                      </div>
	                      <div>
	                        <span>到止盈预估</span>
	                        <b className="profitText">{formatMoney(item.projected_profit_usd_100)}</b>
	                      </div>
	                      <div>
	                        <span>到止损预估</span>
	                        <b className="lossText">{formatMoney(item.projected_loss_usd_100)}</b>
	                      </div>
                      <div>
                        <span>盈亏比</span>
                        <b>{Number.isFinite(item.risk_reward_ratio) ? item.risk_reward_ratio.toFixed(2) : "-"}</b>
                      </div>
                      <div>
                        <span>当前波动</span>
                        <b>{formatPercent(item.move_pct)}</b>
                      </div>
                      <div>
                        <span>状态</span>
                        <b>{item.status}</b>
                      </div>
                      <div>
                        <span>结算状态</span>
                        <b>{item.settlement_state}</b>
                      </div>
	                      <div>
	                        <span>阶段结果</span>
	                        <b className={historyPnlClass({ current_pnl_usd_100: item.settled_pnl_usd_100 })}>
	                          {formatMoney(item.settled_pnl_usd_100)}
	                        </b>
	                      </div>
	                      <div className="wide">
	                        <span>亏损 / 进行中复盘</span>
	                        <b>{item.review_note || "暂无复盘备注"}</b>
	                      </div>
	                      <div className="wide">
	                        <span>多头开单理由</span>
	                        <b>{item.bull_summary || "未记录多头理由"}</b>
	                      </div>
	                      <div className="wide">
	                        <span>空头反驳</span>
	                        <b>{item.bear_summary || "未记录空头反驳"}</b>
	                      </div>
	                      <div className="wide">
	                        <span>裁判裁决依据</span>
	                        <b>{item.adjudicator_summary || "未记录裁决依据"}</b>
	                      </div>
	                      <div>
	                        <span>最终裁决 / 原始判断</span>
	                        <b>{item.final_verdict || item.signal_direction || "继续观察"}</b>
                      </div>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}

function ChartDrawer({
  open,
  onClose,
  candles,
  signal,
  selectedCoin,
  selectedTimeframe,
  candleState,
  setSelectedCoin,
  setSelectedTimeframe,
  historyItems,
  historyState,
  baseCapital,
  historyHitRateLabel,
  historySampleCount,
}) {
  return (
    <div className={`chartDrawer ${open ? "open" : ""}`} aria-hidden={!open}>
      <div className="chartDrawerBackdrop" onClick={onClose} />
      <aside className="chartDrawerPanel">
        <div className="chartDrawerHeader">
          <div>
            <p className="eyebrow">K线观察</p>
            <h2>{selectedCoin} · {selectedTimeframe}</h2>
          </div>
          <button className="chartTrigger" onClick={onClose}>关闭</button>
        </div>
        <div className="chartDrawerControls">
          <div className="drawerControlBlock">
            <span>币种</span>
            <div className="segmentWrap">
              {coins.map((coin) => (
                <button
                  key={`drawer-${coin}`}
                  className={coin === selectedCoin ? "active" : ""}
                  onClick={() => setSelectedCoin(coin)}
                >
                  {coin}
                </button>
              ))}
            </div>
          </div>
          <div className="drawerControlBlock">
            <div className="drawerControlHeading">
              <span>时间线</span>
              <TimeframeHitRate label={historyHitRateLabel} sampleCount={historySampleCount} />
            </div>
            <div className="segmentWrap timeframeWrap">
              {timeframes.map((timeframe) => (
                <button
                  key={`drawer-${timeframe}`}
                  className={timeframe === selectedTimeframe ? "active" : ""}
                  onClick={() => setSelectedTimeframe(timeframe)}
                >
                  {timeframe}
                </button>
              ))}
            </div>
          </div>
        </div>
        <MarketChart
          candles={candles}
          signal={signal}
          selectedCoin={selectedCoin}
          selectedTimeframe={selectedTimeframe}
          candleState={candleState}
        />
        <HistoryPerformancePanel
          historyState={historyState}
          historyItems={historyItems}
          baseCapital={baseCapital}
          selectedCoin={selectedCoin}
          selectedTimeframe={selectedTimeframe}
        />
      </aside>
    </div>
  );
}

function Overview({ selectedCoin, selectedTimeframe, setSelectedCoin }) {
  const rows = coins.map((coin) => {
    const signal = signalMatrix[coin][selectedTimeframe];
    return { coin, ...signal };
  });

  return (
    <section className="panel overviewPanel">
      <div className="panelHeader compact">
        <div>
          <p className="eyebrow">同周期对比</p>
          <h2>{selectedTimeframe} 谁更适合看</h2>
        </div>
      </div>
      <div className="overviewRows">
        {rows.map((row) => (
          <button
            className={`overviewRow ${row.coin === selectedCoin ? "active" : ""}`}
            key={row.coin}
            onClick={() => setSelectedCoin(row.coin)}
          >
            <strong>{row.coin}</strong>
            <span className={`pill ${directionClass(row.direction)}`}>{row.direction}</span>
            <b>{row.confidence}%</b>
            <em>{row.action}</em>
          </button>
        ))}
      </div>
    </section>
  );
}

function FeatureStrips() {
  return (
    <section className="featureStrips">
      <article>
        <span>第一批已接</span>
        <strong>OKX K线、资金费率、持仓量、24H成交额</strong>
      </article>
      <article>
        <span>页面目标</span>
        <strong>一分钟看懂方向，不堆交易所噪音</strong>
      </article>
      <article>
        <span>本期新增</span>
        <strong>图表观察区 + 本金模拟盈亏窗口</strong>
      </article>
    </section>
  );
}

export function App() {
  const [selectedCoin, setSelectedCoin] = useState("BTC");
  const [selectedTimeframe, setSelectedTimeframe] = useState("15分钟");
  const [selectedProfile, setSelectedProfile] = useState("rui");
  const [capital, setCapital] = useState(200);
  const [leverage, setLeverage] = useState(10);
  const [apiSignal, setApiSignal] = useState(null);
  const [apiState, setApiState] = useState("idle");
  const [candles, setCandles] = useState([]);
  const [candleState, setCandleState] = useState("loading");
  const [chartOpen, setChartOpen] = useState(false);
  const [historyPerformance, setHistoryPerformance] = useState(null);
  const [historyState, setHistoryState] = useState("loading");
  const [judgmentLibrary, setJudgmentLibrary] = useState(null);
  const [judgmentState, setJudgmentState] = useState("loading");
  const [positions, setPositions] = useState([]);
  const [positionsState, setPositionsState] = useState("loading");
  const [positionsRefreshKey, setPositionsRefreshKey] = useState(0);

  const fallbackSignal = useMemo(() => signalMatrix[selectedCoin][selectedTimeframe], [selectedCoin, selectedTimeframe]);
  const signal = useMemo(() => {
    if (apiSignal) return normalizeApiSignal(apiSignal);
    if (apiState === "fallback") return normalizeApiSignal(fallbackSignal);
    return normalizeApiSignal(loadingSignal);
  }, [apiSignal, apiState, fallbackSignal]);
  const remainingTime = useTimeframeCountdown(selectedTimeframe);

	  useEffect(() => {
	    const controller = new AbortController();
    const apiTimeframe = timeframeApiKeys[selectedTimeframe];

    setApiState("loading");
    const params = new URLSearchParams({ timeframe: apiTimeframe, profile: selectedProfile });
    fetch(`http://127.0.0.1:8000/api/signals/${selectedCoin}?${params.toString()}`, {
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error("API request failed");
        return response.json();
      })
      .then((payload) => {
        setApiSignal(normalizeApiSignal(payload));
        setApiState("connected");
      })
      .catch((error) => {
        if (error.name === "AbortError") return;
        setApiSignal(null);
        setApiState("fallback");
      });

    return () => controller.abort();
  }, [selectedCoin, selectedTimeframe, selectedProfile]);

  useEffect(() => {
    const controller = new AbortController();

	    setJudgmentState("loading");
	    const params = new URLSearchParams({ limit: "200", profile: selectedProfile });
	    fetch(`http://127.0.0.1:8000/api/history/judgment-library?${params.toString()}`, {
	      signal: controller.signal,
	    })
      .then((response) => {
        if (!response.ok) throw new Error("Judgment library request failed");
        return response.json();
      })
      .then((payload) => {
        setJudgmentLibrary(payload);
        setJudgmentState("connected");
      })
      .catch((error) => {
        if (error.name === "AbortError") return;
        setJudgmentLibrary(null);
        setJudgmentState("fallback");
      });

    return () => controller.abort();
	  }, [selectedCoin, selectedTimeframe, selectedProfile]);

	  useEffect(() => {
	    const controller = new AbortController();
	    const params = new URLSearchParams({ limit: "20", profile: selectedProfile });

	    setPositionsState("loading");
	    fetch(`http://127.0.0.1:8000/api/positions?${params.toString()}`, {
	      signal: controller.signal,
	    })
	      .then((response) => {
	        if (!response.ok) throw new Error("Positions request failed");
	        return response.json();
	      })
	      .then((payload) => {
	        setPositions(payload);
	        setPositionsState("connected");
	      })
	      .catch((error) => {
	        if (error.name === "AbortError") return;
	        setPositions([]);
	        setPositionsState("fallback");
	      });

	    return () => controller.abort();
	  }, [selectedProfile, positionsRefreshKey]);

  useEffect(() => {
    const controller = new AbortController();
    const apiTimeframe = timeframeApiKeys[selectedTimeframe];

    setCandleState("loading");
    fetch(`http://127.0.0.1:8000/api/candles/${selectedCoin}?timeframe=${apiTimeframe}&limit=48`, {
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error("Chart request failed");
        return response.json();
      })
      .then((payload) => {
        setCandles(payload);
        setCandleState("connected");
      })
      .catch((error) => {
        if (error.name === "AbortError") return;
        setCandles(buildMockCandles(signalMatrix[selectedCoin][selectedTimeframe], selectedTimeframe));
        setCandleState("fallback");
      });

    return () => controller.abort();
  }, [selectedCoin, selectedTimeframe]);

  useEffect(() => {
    const controller = new AbortController();

	    setHistoryState("loading");
	    const params = new URLSearchParams({ limit: "100", profile: selectedProfile });
	    fetch(`http://127.0.0.1:8000/api/history/performance?${params.toString()}`, {
	      signal: controller.signal,
	    })
      .then((response) => {
        if (!response.ok) throw new Error("History request failed");
        return response.json();
      })
      .then((payload) => {
        setHistoryPerformance(payload);
        setHistoryState("connected");
      })
      .catch((error) => {
        if (error.name === "AbortError") return;
        setHistoryPerformance(null);
        setHistoryState("fallback");
      });

    return () => controller.abort();
	  }, [selectedCoin, selectedTimeframe, selectedProfile]);

  const filteredHistoryItems = useMemo(() => {
    if (!historyPerformance?.items?.length) return [];
    const apiTimeframe = timeframeApiKeys[selectedTimeframe];

    return historyPerformance.items
      .filter((item) => item.coin === selectedCoin && item.timeframe === apiTimeframe)
      .slice(0, 8);
  }, [historyPerformance, selectedCoin, selectedTimeframe]);

  const historyBaseCapital = historyPerformance?.base_capital_usd ?? 100;
  const historyHitRateLabel = useMemo(() => formatHitRateLabel(filteredHistoryItems), [filteredHistoryItems]);
  const currentLessons = useMemo(() => {
    const lessons = judgmentLibrary?.lessons ?? [];
    const apiTimeframe = timeframeApiKeys[selectedTimeframe];
    const exactMatch = lessons.filter((lesson) => lesson.coin === selectedCoin && lesson.timeframe === apiTimeframe);
    if (exactMatch.length) return exactMatch;
    return lessons.filter((lesson) => lesson.coin === selectedCoin).slice(0, 2);
  }, [judgmentLibrary, selectedCoin, selectedTimeframe]);

  return (
    <main className="appShell">
      <Header apiState={apiState} />

      <section className="dashboardGrid">
        <div className="primaryColumn">
	          <DecisionPanel
	            selectedCoin={selectedCoin}
	            selectedTimeframe={selectedTimeframe}
	            selectedProfile={selectedProfile}
	            signal={signal}
	            remainingTime={remainingTime}
	            onOpenChart={() => setChartOpen(true)}
	            onSimulationSaved={() => setPositionsRefreshKey((value) => value + 1)}
	          />
          <p className={`apiNotice inlineNotice ${apiState}`}>
            {apiState === "connected" && "已连接后端 AI 判断接口，主价格来自 OKX 合约行情，Binance 仅作为跨交易所参照。"}
            {apiState === "loading" && "正在更新本周期 AI 判断。"}
            {apiState === "fallback" && "后端暂未返回结果，当前展示本地模拟数据兜底。"}
            {apiState === "idle" && "等待首次请求。"}
          </p>
          <MarketPulsePanel signal={signal} />
          <section className="insightSplit">
            <ReasonPanel signal={signal} />
            <ReferenceSourcesPanel
              sources={signal.reference_sources}
              lessons={judgmentState === "connected" ? currentLessons : []}
            />
          </section>
        </div>

        <aside className="secondaryColumn">
          <Selector
            selectedCoin={selectedCoin}
            setSelectedCoin={setSelectedCoin}
            selectedTimeframe={selectedTimeframe}
            setSelectedTimeframe={setSelectedTimeframe}
            selectedProfile={selectedProfile}
            setSelectedProfile={setSelectedProfile}
          />
	          <AgentDebatePanel signal={signal} apiState={apiState} />
	          <SimulatedPositionsPanel
	            positions={positions}
	            state={positionsState}
	            selectedProfile={selectedProfile}
	          />
	          <div className="controlMetaPanel">
            <TimeframeHitRate label={historyHitRateLabel} sampleCount={filteredHistoryItems.length} />
          </div>
          <Overview
            selectedCoin={selectedCoin}
            selectedTimeframe={selectedTimeframe}
            setSelectedCoin={setSelectedCoin}
          />
          <WrongDirectionTool
            signal={signal}
            defaultCapital={capital}
            defaultLeverage={leverage}
          />
        </aside>
      </section>

      <ChartDrawer
        open={chartOpen}
        onClose={() => setChartOpen(false)}
        candles={candles}
        signal={signal}
        selectedCoin={selectedCoin}
        selectedTimeframe={selectedTimeframe}
        candleState={candleState}
        setSelectedCoin={setSelectedCoin}
        setSelectedTimeframe={setSelectedTimeframe}
        historyItems={filteredHistoryItems}
        historyState={historyState}
        baseCapital={historyBaseCapital}
        historyHitRateLabel={historyHitRateLabel}
        historySampleCount={filteredHistoryItems.length}
      />
      <p className="disclaimer">风险提示：页面内容仅用于行情分析展示，不构成投资建议。合约交易风险极高，请自行判断。</p>
    </main>
  );
}

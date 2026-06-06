from xml.etree import ElementTree

import httpx


COINDESK_RSS_URL = "https://www.coindesk.com/arc/outboundfeeds/rss/"

COIN_KEYWORDS = {
    "BTC": ("bitcoin", "btc"),
    "ETH": ("ethereum", "eth"),
    "SOL": ("solana", "sol"),
    "BNB": ("bnb", "binance coin", "binance"),
    "XRP": ("xrp", "ripple"),
}

BULLISH_HINTS = ("inflow", "approval", "surge", "rally", "gain", "adoption", "buy", "bull")
BEARISH_HINTS = ("hack", "outflow", "lawsuit", "drop", "sell", "ban", "liquidation", "bear")


class NewsFeed:
    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self.http_client = http_client or httpx.Client(timeout=8.0, follow_redirects=True)

    def get_items(self, coin: str, timeframe: str) -> list[dict[str, str]]:
        normalized_coin = coin.upper()
        try:
            response = self.http_client.get(COINDESK_RSS_URL)
            response.raise_for_status()
            parsed = self._parse_rss_items(response.text, normalized_coin)
            if parsed:
                return [
                    *parsed[:3],
                    {"title": f"{timeframe} 周期独立判断已刷新", "sentiment": "neutral"},
                ]
        except Exception:
            pass

        return self._fallback_items(normalized_coin, timeframe)

    def _parse_rss_items(self, xml_text: str, coin: str) -> list[dict[str, str]]:
        root = ElementTree.fromstring(xml_text)
        keywords = COIN_KEYWORDS.get(coin, ())
        items: list[dict[str, str]] = []

        for item in root.findall(".//item"):
            title = (item.findtext("title") or "").strip()
            if not title:
                continue

            lowered = title.lower()
            if keywords and not any(keyword in lowered for keyword in keywords):
                continue

            items.append(
                {
                    "title": self._localize_title(title, coin),
                    "sentiment": self._infer_sentiment(lowered),
                }
            )

        return items

    def _infer_sentiment(self, lowered_title: str) -> str:
        if any(keyword in lowered_title for keyword in BULLISH_HINTS):
            return "bullish"
        if any(keyword in lowered_title for keyword in BEARISH_HINTS):
            return "bearish"
        return "neutral"

    def _localize_title(self, title: str, coin: str) -> str:
        lowered = title.lower()
        coin_name = {
            "BTC": "比特币",
            "ETH": "以太坊",
            "SOL": "Solana",
            "BNB": "BNB",
            "XRP": "XRP",
        }.get(coin, coin)

        if "liquidation" in lowered:
            return f"{coin_name} 附近出现较大清算压力，短线波动加剧"
        if "etf" in lowered and "inflow" in lowered:
            return f"{coin_name} 相关 ETF 资金继续流入，情绪偏强"
        if "back above" in lowered or "surge" in lowered or "rally" in lowered:
            return f"{coin_name} 短线重新走强，价格回到关键区间上方"
        if "plunge" in lowered or "drop" in lowered or "falls" in lowered or "crash" in lowered:
            return f"{coin_name} 相关市场继续承压，短线偏弱"
        if "upgrade" in lowered:
            return f"{coin_name} 生态更新消息出现，市场在评估后续影响"
        if "tokenization" in lowered or "public" in lowered:
            return "加密行业出现新的资本市场进展，情绪偏中性"
        if "tax" in lowered or "house" in lowered or "senate" in lowered or "bill" in lowered:
            return "美国监管与立法动态更新，市场关注政策影响"
        if "meme" in lowered or "dogecoin" in lowered or "shiba" in lowered:
            return "高波动山寨板块走弱，风险偏好有所回落"

        sentiment = self._infer_sentiment(lowered)
        sentiment_map = {
            "bullish": "偏多",
            "bearish": "偏空",
            "neutral": "中性",
        }
        return f"{coin_name} 相关资讯更新，当前舆情{sentiment_map[sentiment]}"

    def _fallback_items(self, coin: str, timeframe: str) -> list[dict[str, str]]:
        shared = [{"title": "市场等待新一轮宏观数据", "sentiment": "neutral"}]
        coin_specific = {
            "BTC": [{"title": "ETF 资金流保持净流入", "sentiment": "bullish"}],
            "ETH": [{"title": "以太坊跟随大盘但强度一般", "sentiment": "neutral"}],
            "SOL": [{"title": "强势币短线活跃度继续偏高", "sentiment": "bullish"}],
            "BNB": [{"title": "盘口承接一般，反弹持续性待确认", "sentiment": "bearish"}],
            "XRP": [{"title": "补涨预期仍在，但成交活跃度偏弱", "sentiment": "neutral"}],
        }
        timeframe_note = {"title": f"{timeframe} 周期独立判断已刷新", "sentiment": "neutral"}
        return [*coin_specific.get(coin, []), *shared, timeframe_note]

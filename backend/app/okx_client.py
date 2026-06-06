import httpx

from app.market_signal_engine import Candle, ContractMetrics


OKX_BASE_URL = "https://www.okx.com"


class OkxClientError(RuntimeError):
    pass


def okx_inst_id_for_coin(coin: str) -> str:
    return f"{coin.upper()}-USDT-SWAP"


def okx_bar_for_timeframe(timeframe: str) -> str:
    mapping = {
        "1m": "1m",
        "5m": "5m",
        "15m": "15m",
        "30m": "30m",
        "1h": "1H",
        "4h": "4H",
        "1d": "1D",
    }
    return mapping[timeframe]


class OkxClient:
    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self.http_client = http_client or httpx.Client(base_url=OKX_BASE_URL, timeout=10.0)

    def fetch_candles(self, coin: str, timeframe: str, limit: int = 100) -> list[Candle]:
        response = self.http_client.get(
            f"{OKX_BASE_URL}/api/v5/market/candles",
            params={
                "instId": okx_inst_id_for_coin(coin),
                "bar": okx_bar_for_timeframe(timeframe),
                "limit": str(limit),
            },
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "0":
            raise OkxClientError(f"OKX API error: {payload.get('msg') or payload.get('code')}")

        return [
            Candle(
                timestamp=row[0],
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
            )
            for row in payload.get("data", [])
        ]

    def fetch_contract_metrics(self, coin: str) -> ContractMetrics:
        inst_id = okx_inst_id_for_coin(coin)
        funding = self._get_okx_data(
            "/api/v5/public/funding-rate",
            {"instId": inst_id},
        )
        open_interest = self._get_okx_data(
            "/api/v5/public/open-interest",
            {"instType": "SWAP", "instId": inst_id},
        )
        ticker = self._get_okx_data(
            "/api/v5/market/ticker",
            {"instId": inst_id},
        )

        funding_row = funding[0] if funding else {}
        open_interest_row = open_interest[0] if open_interest else {}
        ticker_row = ticker[0] if ticker else {}

        return ContractMetrics(
            funding_rate=_optional_float(funding_row.get("fundingRate")),
            open_interest=_optional_float(open_interest_row.get("oiCcy") or open_interest_row.get("oi")),
            open_interest_currency=coin.upper() if open_interest_row.get("oiCcy") else "张",
            volume_24h=_optional_float(ticker_row.get("volCcy24h") or ticker_row.get("vol24h")),
        )

    def fetch_last_price(self, coin: str) -> float | None:
        ticker = self._get_okx_data(
            "/api/v5/market/ticker",
            {"instId": okx_inst_id_for_coin(coin)},
        )
        ticker_row = ticker[0] if ticker else {}
        return _optional_float(ticker_row.get("last"))

    def fetch_order_book_summary(self, coin: str, depth: int = 20) -> dict[str, float]:
        rows = self._get_okx_data(
            "/api/v5/market/books",
            {"instId": okx_inst_id_for_coin(coin), "sz": str(depth)},
        )
        row = rows[0] if rows else {"bids": [], "asks": []}
        bid_depth = sum(float(level[1]) for level in row.get("bids", []))
        ask_depth = sum(float(level[1]) for level in row.get("asks", []))
        total_depth = bid_depth + ask_depth
        imbalance = (bid_depth - ask_depth) / total_depth if total_depth else 0.0

        return {
            "bid_depth": bid_depth,
            "ask_depth": ask_depth,
            "imbalance": round(imbalance, 4),
        }

    def _get_okx_data(self, path: str, params: dict[str, str]) -> list:
        response = self.http_client.get(f"{OKX_BASE_URL}{path}", params=params)
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "0":
            raise OkxClientError(f"OKX API error: {payload.get('msg') or payload.get('code')}")
        return payload.get("data", [])


def _optional_float(value: str | None) -> float | None:
    if value in (None, ""):
        return None
    return float(value)

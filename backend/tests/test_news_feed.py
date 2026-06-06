import httpx

from app.news_feed import NewsFeed


def test_news_feed_parses_matching_rss_items():
    xml = """
    <rss><channel>
      <item><title>Bitcoin rally extends as ETF inflow stays strong</title></item>
      <item><title>Ethereum developers discuss upgrade timeline</title></item>
      <item><title>Bitcoin liquidation risk rises near resistance</title></item>
    </channel></rss>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=xml)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    items = NewsFeed(http_client=client).get_items("BTC", "15m")

    assert len(items) >= 2
    assert any("比特币" in item["title"] for item in items)
    assert all("Bitcoin rally" not in item["title"] for item in items)
    assert any(item["sentiment"] == "bullish" for item in items)
    assert any("15m" in item["title"] for item in items)


def test_news_feed_returns_coin_and_timeframe_context():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    items = NewsFeed(http_client=client).get_items("BTC", "15m")

    assert len(items) >= 2
    assert any("ETF" in item["title"] for item in items)
    assert any("15m" in item["title"] for item in items)

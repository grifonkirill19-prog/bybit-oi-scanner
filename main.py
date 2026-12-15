import json
import os
import urllib.request
import urllib.error

BASE = "https://api.coinalyze.net/v1"


def get_data(endpoint):
    request = urllib.request.Request(
        BASE + endpoint,
        headers={
            "api_key": os.environ["COINALYZE_API_KEY"],
            "User-Agent": "OI-Scanner"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def main():
    print("Проверяем Coinalyze API...")

    exchanges = get_data("/exchanges")
    print("\nБиржи, содержащие Bybit:")

    for exchange in exchanges:
        if "bybit" in (
            exchange.get("name", "") + exchange.get("code", "")
        ).lower():
            print(exchange)

    markets = get_data("/future-markets")

    bybit_markets = [
        market for market in markets
        if "bybit" in market.get("exchange", "").lower()
        and market.get("quote_asset") == "USDT"
        and market.get("is_perpetual") is True
        and market.get("margined") == "STABLE"
    ]

    print("\nКоличество Bybit USDT perpetual:", len(bybit_markets))
    print("\nПервые 10 контрактов:")

    for market in bybit_markets[:10]:
        print(market)


if __name__ == "__main__":
    main()

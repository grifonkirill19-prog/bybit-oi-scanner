
import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://api.bytick.com"
THRESHOLD = 5.0
INTERVAL = "15min"


def get_json(url, params):
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{url}?{query}",
        headers={"User-Agent": "Bybit-OI-Scanner"}
    )

    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode())

            if data.get("retCode") != 0:
                raise RuntimeError(data.get("retMsg", "Bybit API error"))

            return data["result"]

        except Exception:
            if attempt == 2:
                raise
            time.sleep(2)


def get_symbols():
    symbols = []
    cursor = ""

    while True:
        params = {
            "category": "linear",
            "status": "Trading",
            "limit": 1000
        }

        if cursor:
            params["cursor"] = cursor

        result = get_json(
            BASE + "/v5/market/instruments-info",
            params
        )

        for item in result["list"]:
            if (
                item.get("quoteCoin") == "USDT"
                and item.get("settleCoin") == "USDT"
            ):
                symbols.append(item["symbol"])

        cursor = result.get("nextPageCursor", "")
        if not cursor:
            break

    return sorted(set(symbols))


def check_symbol(symbol):
    result = get_json(
        BASE + "/v5/market/open-interest",
        {
            "category": "linear",
            "symbol": symbol,
            "intervalTime": INTERVAL,
            "limit": 2
        }
    )

    data = result.get("list", [])

    if len(data) < 2:
        return None

    data.sort(key=lambda x: int(x["timestamp"]), reverse=True)

    current = float(data[0]["openInterest"])
    previous = float(data[1]["openInterest"])

    if previous <= 0:
        return None

    change = (current - previous) / previous * 100

    if abs(change) < THRESHOLD:
        return None

    return {
        "symbol": symbol,
        "change": change,
        "current": current,
        "previous": previous
    }


def send_telegram(message):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": message
    }).encode()

    request = urllib.request.Request(url, data=payload)

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode())

    if not result.get("ok"):
        raise RuntimeError("Telegram send error")


def main():
    print("Starting Bybit OI Scanner...")

    symbols = get_symbols()
    print(f"Found {len(symbols)} USDT contracts")

    alerts = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        tasks = {
            executor.submit(check_symbol, symbol): symbol
            for symbol in symbols
        }

        for future in as_completed(tasks):
            symbol = tasks[future]

            try:
                result = future.result()
                if result:
                    alerts.append(result)
            except Exception as error:
                print(f"Error {symbol}: {error}")

    alerts.sort(
        key=lambda x: abs(x["change"]),
        reverse=True
    )

    print(f"Found {len(alerts)} OI changes above 5%")

    if not alerts:
        print("No qualifying changes")
        return

    lines = [
        "📊 BYBIT OI SCANNER",
        "⏱ Изменение Open Interest за 15 минут",
        "Порог: ±5%",
        ""
    ]

    for item in alerts:
        change = item["change"]
        emoji = "🟢" if change > 0 else "🔴"

        lines.extend([
            f"{emoji} {item['symbol']}",
            f"OI: {change:+.2f}%",
            f"Было: {item['previous']:,.2f}",
            f"Стало: {item['current']:,.2f}",
            ""
        ])

    message = "\n".join(lines)

    for start in range(0, len(message), 3500):
        send_telegram(message[start:start + 3500])

    print("Telegram notifications sent!")


if __name__ == "__main__":
    main()

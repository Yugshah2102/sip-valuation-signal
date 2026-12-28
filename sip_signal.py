import time
import requests
from flask import Flask, render_template_string, request

# fund, NSE index name, median PE (check and update every few months)
FUNDS = [
    ("Parag Parikh Flexi Cap", "NIFTY 500", 23.51),
    ("Motilal Oswal Midcap", "NIFTY MIDCAP 150", 33.1),            # 10Y median
    ("HDFC Large and Mid Cap", "NIFTY LARGEMIDCAP 250", 25.05),
    ("HDFC Small Cap", "NIFTY SMALLCAP 250", 28.33),
]
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json",
           "Referer": "https://www.nseindia.com/"}
cache = {"at": 0, "data": {}, "stamp": ""}
app = Flask(__name__)


def fetch_nse():
    """Return ({index: row}, error). Cached for 60 seconds."""
    if time.time() - cache["at"] < 60:
        return cache, None
    try:
        s = requests.Session()
        s.headers.update(HEADERS)
        s.get("https://www.nseindia.com", timeout=10)  # sets cookies
        r = s.get("https://www.nseindia.com/api/allIndices", timeout=10)
        r.raise_for_status()
        cache.update(at=time.time(), data={d["index"]: d for d in r.json()["data"]},
                     stamp=time.strftime("%d %b %Y %H:%M:%S"))
        return cache, None
    except (requests.RequestException, ValueError, KeyError) as e:
        return cache, f"NSE se data nahi aaya ({type(e).__name__}). Thodi der baad reload karo."


def signal(gap):
    """(color, label, extra-money weight) from % gap vs median PE."""
    if gap <= -15:
        return "#8e44ec", "BUY NOW", 2
    if gap < -3:
        return "#1f9d55", "Zyada kharido", 1
    if gap <= 5:
        return "#e0a800", "Normal", 0
    return "#d93636", "Extra mat kharido", 0


PAGE = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="300"><title>SIP Signal</title>
<style>body{font-family:system-ui;max-width:640px;margin:auto;padding:16px}
.c{border-left:10px solid;background:#f5f5f7;padding:12px;margin:12px 0;border-radius:8px}
.b{height:12px;border-radius:6px;margin:8px 0}</style>
<h1>SIP Valuation Signal</h1>
<form>Extra amount ₹ <input name="extra" type="number" min="0" value="{{extra}}"> <button>Calculate</button></form>
<p>NSE data liya: {{stamp or "abhi nahi"}}</p>
{% if error %}<p style="color:#d93636">{{error}}</p>{% endif %}
{% for r in rows %}<div class="c" style="border-color:{{r.color}}">
<b>{{r.fund}}</b><br><b style="color:{{r.color}}">{{r.label}}</b> ({{"%+.1f"|format(r.gap)}}% vs median)
<div class="b" style="background:{{r.color}};width:{{r.width}}%"></div>
{{r.index}}: {{r.last}} ({{r.change}}% today)<br>PE {{r.pe}} / median {{r.median}}<br>Extra: ₹{{r.amount}}
</div>{% endfor %}"""


@app.route("/")
def home():
    extra = max(request.args.get("extra", 5000, type=float), 0)
    c, error = fetch_nse()
    rows = []
    for fund, index, median in FUNDS:
        d = c["data"].get(index)
        try:
            pe = float(d["pe"])
        except (TypeError, KeyError, ValueError):
            continue
        gap = (pe / median - 1) * 100
        color, label, weight = signal(gap)
        rows.append(dict(fund=fund, index=index, median=median, pe=pe, gap=gap,
                         color=color, label=label, weight=weight,
                         width=min(100, max(4, abs(gap) * 5)),
                         last=d.get("last"), change=d.get("percentChange")))
    if c["data"] and len(rows) < len(FUNDS):
        error = (error or "") + " Kuch index NSE data mein nahi mile; naam check karo."
    total = sum(r["weight"] for r in rows)
    for r in rows:
        r["amount"] = round(extra * r["weight"] / total) if total else 0
    rows.sort(key=lambda r: r["gap"])
    return render_template_string(PAGE, rows=rows, error=error,
                                  stamp=c["stamp"], extra=int(extra))


if __name__ == "__main__":
    app.run()

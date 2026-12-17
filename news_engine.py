import os, json, time, hashlib, logging
from datetime import datetime, timezone
import requests
import feedparser
log = logging.getLogger("NewsEngine")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/" + GEMINI_MODEL + ":generateContent"
RSS_FEEDS = {
    "crypto": ["https://www.coindesk.com/arc/outboundfeeds/rss/", "https://cointelegraph.com/rss"],
    "macro": ["https://www.federalreserve.gov/feeds/press_all.xml", "https://www.bls.gov/feed/bls_latest.rss"]
}
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "HumanPaperBot/1.0"})
def article_id(url, title):
    raw = (url.strip() + title.strip()).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
def fetch_news():
    articles = []
    for category, feeds in RSS_FEEDS.items():
        for feed_url in feeds:
            try:
                r = SESSION.get(feed_url, timeout=15)
                r.raise_for_status()
                feed = feedparser.parse(r.content)
                for entry in feed.entries[:10]:
                    title = str(entry.get("title", "")).strip()
                    link = str(entry.get("link", "")).strip()
                    if not title or not link:
                        continue
                    articles.append({"id": article_id(link, title), "title": title[:400], "summary": str(entry.get("summary", "")).strip()[:2000], "url": link, "published": str(entry.get("published", "")), "source": category})
            except Exception as e:
                log.warning("Feed fail %s %s", feed_url, e)
    uniq = {}
    for a in articles:
        uniq[a["id"]] = a
    return list(uniq.values())[:10]
def analyze_with_ai(article):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY missing")
    prompt = f"""You are a cautious financial news analyst. Analyze this news for BTC and GOLD.
Title: {article['title']}
Summary: {article['summary']}
Return ONLY valid JSON:
{{"relevant": true, "credibility": "medium", "importance": "medium", "btc": {{"bias": "bullish", "confidence": 60, "reason": "short"}}, "gold": {{"bias": "neutral", "confidence": 50, "reason": "short"}}, "summary": "short"}}"""
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}
    resp = None
    for attempt in range(3):
        resp = SESSION.post(GEMINI_URL, params={"key": GEMINI_API_KEY}, json=body, timeout=45)
        if resp.status_code not in (429, 500, 502, 503, 504):
            break
        time.sleep(2 ** attempt)
    if not resp.ok:
        resp.raise_for_status()
    payload = resp.json()
    cands = payload.get("candidates", [])
    if not cands:
        raise ValueError("No candidates")
    parts = cands[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if text.startswith("```"):
        text = text.replace("```json", "", 1).replace("```", "").strip()
    result = json.loads(text)
    for asset in ("btc", "gold"):
        item = result.get(asset, {})
        if item.get("bias") not in ("bullish", "bearish", "neutral"):
            raise ValueError("Invalid bias")
        item["confidence"] = int(item.get("confidence", 0))
        result[asset] = item
    return result
def scan_and_analyze(state):
    processed = set(state.get("processed_news", []))
    articles = fetch_news()
    decisions = []
    for article in articles:
        nid = article["id"]
        if nid in processed:
            continue
        try:
            analysis = analyze_with_ai(article)
            decisions.append({"id": nid, "title": article["title"], "url": article["url"], "published": article["published"], "source": article["source"], "analyzed_at": datetime.now(timezone.utc).isoformat(), "analysis": analysis})
            processed.add(nid)
            time.sleep(1)
        except Exception:
            log.exception("News fail %s", article["title"])
    state["processed_news"] = list(processed)[-1000:]
    state["news_analysis"] = (state.get("news_analysis", []) + decisions)[-200:]
    return decisions
def get_news_bias(decisions, asset):
    key = asset.lower()
    if key not in ("btc", "gold"):
        raise ValueError("Asset must be BTC or GOLD")
    rel = []
    for item in decisions:
        analysis = item.get("analysis", {})
        if not analysis.get("relevant", False):
            continue
        if analysis.get("credibility") not in ("high", "medium"):
            continue
        # Sirf BADI News - Importance HIGH + Confidence 80+
        if analysis.get("importance") != "high":
            continue
        d = analysis.get(key, {})
        bias = d.get("bias")
        try:
            conf = int(d.get("confidence", 0))
        except Exception:
            continue
        if bias not in ("bullish", "bearish"):
            continue
        if conf < 80:
            continue
        rel.append({"bias": bias, "confidence": conf, "reason": d.get("reason", ""), "title": item.get("title", ""), "url": item.get("url", "")})
    if not rel:
        return None
    rel.sort(key=lambda x: x["confidence"], reverse=True)
    return rel[0]

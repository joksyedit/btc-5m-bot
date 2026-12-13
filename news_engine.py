import os
import json
import time
import hashlib
import logging
from datetime import datetime, timezone

import requests
import feedparser

log = logging.getLogger("NewsEngine")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    + GEMINI_MODEL
    + ":generateContent"
)

RSS_FEEDS = {
    "crypto": [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss"
    ],
    "macro": [
        "https://www.federalreserve.gov/feeds/press_all.xml",
        "https://www.bls.gov/feed/news_release/rss.xml"
    ]
}

MAX_NEWS_PER_RUN = 10
MAX_PROCESSED_NEWS = 1000

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "HumanPaperBot/1.0"
})


def article_id(url, title):
    raw = (url.strip() + title.strip()).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def fetch_news():
    articles = []

    for category, feeds in RSS_FEEDS.items():
        for feed_url in feeds:
            try:
                response = SESSION.get(
                    feed_url,
                    timeout=15
                )
                response.raise_for_status()

                feed = feedparser.parse(response.content)

                for entry in feed.entries[:10]:
                    title = entry.get("title", "").strip()
                    link = entry.get("link", "").strip()

                    if not title or not link:
                        continue

                    summary = entry.get(
                        "summary", ""
                    ).strip()

                    published = entry.get(
                        "published", ""
                    )

                    articles.append({
                        "id": article_id(link, title),
                        "title": title[:400],
                        "summary": summary[:2000],
                        "url": link,
                        "published": published[:100],
                        "source": category
                    })

            except Exception:
                log.exception(
                    "News feed failed: %s",
                    feed_url
                )

    unique = {}

    for article in articles:
        unique[article["id"]] = article

    return list(unique.values())[:MAX_NEWS_PER_RUN]


def analyze_with_ai(article):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing")

    prompt = f"""
You are a cautious financial news analyst.

Analyze this news for BTC and GOLD.

NEWS:
Title: {article['title']}
Summary: {article['summary']}
Source category: {article['source']}
Published: {article['published']}

Rules:
1. Do not invent facts.
2. If news is old, unclear or irrelevant, mark it accordingly.
3. Separate BTC and GOLD impacts.
4. A bullish headline does not guarantee a bullish price reaction.
5. Consider whether the news is already widely expected.
6. Never give a guaranteed prediction.
7. News analysis is NOT a trade entry signal.
8. Use neutral when direction is uncertain.

Return ONLY valid JSON with this exact structure:

{{
  "relevant": true,
  "credibility": "medium",
  "importance": "medium",
  "btc": {{
    "bias": "bullish",
    "confidence": 60,
    "reason": "short explanation"
  }},
  "gold": {{
    "bias": "neutral",
    "confidence": 50,
    "reason": "short explanation"
  }},
  "summary": "short news summary"
}}

Allowed bias: bullish, bearish, neutral.
Allowed credibility: high, medium, low, unverified.
Allowed importance: high, medium, low.
Confidence must be an integer from 0 to 100.
"""

    response = SESSION.post(
        GEMINI_URL,
        params={"key": GEMINI_API_KEY},
        json={
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json"
            }
        },
        timeout=35
    )

    response.raise_for_status()

    payload = response.json()

    text = (
        payload["candidates"][0]["content"]
        ["parts"][0]["text"]
    )

    result = json.loads(text)

    for asset in ("btc", "gold"):
        item = result.get(asset, {})

        if item.get("bias") not in (
            "bullish", "bearish", "neutral"
        ):
            raise ValueError("Invalid AI bias")

        confidence = int(item.get("confidence", 0))

        if not 0 <= confidence <= 100:
            raise ValueError("Invalid confidence")

    return result


def scan_and_analyze(state):
    """
    Fetches new news and analyzes it once.
    Returns news analysis results.
    Does NOT open trades.
    """

    processed = set(
        state.get("processed_news", [])
    )

    articles = fetch_news()
    decisions = []

    for article in articles:
        news_id = article["id"]

        if news_id in processed:
            continue

        try:
            analysis = analyze_with_ai(article)

            decision = {
                "id": news_id,
                "title": article["title"],
                "url": article["url"],
                "published": article["published"],
                "source": article["source"],
                "analyzed_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "analysis": analysis
            }

            decisions.append(decision)

            processed.add(news_id)

            log.info(
                "News analyzed: %s",
                article["title"]
            )

            time.sleep(1)

        except Exception:
            log.exception(
                "News analysis failed: %s",
                article["title"]
            )

            # Failed news is not marked processed.
            # It can be retried in a later run.

    state["processed_news"] = list(
        processed
    )[-MAX_PROCESSED_NEWS:]

    state["news_analysis"] = (
        state.get("news_analysis", []) + decisions
    )[-200:]

    return decisions


def get_news_bias(decisions, asset):
    """
    Returns the strongest recent news bias.
    asset must be BTC or GOLD.
    """

    key = asset.lower()

    relevant = []

    for item in decisions:
        analysis = item.get("analysis", {})

        if not analysis.get("relevant", False):
            continue

        if analysis.get("credibility") not in (
            "high", "medium"
        ):
            continue

        impact = analysis.get("importance")

        if impact not in ("high", "medium"):
            continue

        asset_data = analysis.get(key, {})

        bias = asset_data.get("bias")
        confidence = int(
            asset_data.get("confidence", 0)
        )

        if bias not in ("bullish", "bearish", "neutral"):
            continue

        if confidence < 60:
            continue

        relevant.append({
            "bias": bias,
            "confidence": confidence,
            "reason": asset_data.get("reason", ""),
            "title": item.get("title", ""),
            "url": item.get("url", "")
        })

    if not relevant:
        return {
            "bias": "neutral",
            "confidence": 0,
            "reason": "No qualifying fresh news"
        }

    relevant.sort(
        key=lambda x: x["confidence"],
        reverse=True
    )

    return relevant[0]
  

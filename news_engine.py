import os
import json
import time
import hashlib
import logging
from datetime import datetime, timezone

import requests
import feedparser

log = logging.getLogger("NewsEngine")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
).strip()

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
        "https://www.bls.gov/feed/bls_latest.rss"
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

                if getattr(feed, "bozo", False):
                    log.warning(
                        "RSS parsing warning: %s",
                        feed_url
                    )

                for entry in feed.entries[:10]:
                    title = str(
                        entry.get("title", "")
                    ).strip()

                    link = str(
                        entry.get("link", "")
                    ).strip()

                    if not title or not link:
                        continue

                    summary = str(
                        entry.get("summary", "")
                    ).strip()

                    published = str(
                        entry.get("published", "")
                    )

                    articles.append({
                        "id": article_id(link, title),
                        "title": title[:400],
                        "summary": summary[:2000],
                        "url": link,
                        "published": published[:100],
                        "source": category
                    })

                log.info(
                    "RSS fetched: %s (%s articles)",
                    feed_url,
                    len(feed.entries)
                )

            except Exception as exc:
                log.warning(
                    "News feed failed: %s | %s",
                    feed_url,
                    exc
                )

    unique = {}

    for article in articles:
        unique[article["id"]] = article

    result = list(unique.values())[:MAX_NEWS_PER_RUN]

    log.info("Total unique news collected: %s", len(result))

    return result


def analyze_with_ai(article):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is missing in GitHub Secrets"
        )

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

    request_body = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "responseMimeType": "application/json"
        }
    }

    response = None

    for attempt in range(3):
        response = SESSION.post(
            GEMINI_URL,
            params={"key": GEMINI_API_KEY},
            json=request_body,
            timeout=45
        )

        if response.status_code not in (
            429, 500, 502, 503, 504
        ):
            break

        log.warning(
            "Gemini temporary error: HTTP %s, attempt %s",
            response.status_code,
            attempt + 1
        )

        time.sleep(2 ** attempt)

    if response is None:
        raise RuntimeError("Gemini returned no response")

    if not response.ok:
        log.error(
            "Gemini API HTTP %s: %s",
            response.status_code,
            response.text[:1000]
        )
        response.raise_for_status()

    payload = response.json()

    candidates = payload.get("candidates", [])

    if not candidates:
        raise ValueError(
            "Gemini returned no candidates: "
            + str(payload)[:500]
        )

    content = candidates[0].get("content", {})
    parts = content.get("parts", [])

    text = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict)
    ).strip()

    if not text:
        raise ValueError("Gemini returned empty text")

    if text.startswith("```"):
        text = text.replace("```json", "", 1)
        text = text.replace("```", "").strip()

    result = json.loads(text)

    if not isinstance(result, dict):
        raise ValueError("AI response is not a JSON object")

    if not isinstance(result.get("relevant"), bool):
        raise ValueError("Invalid relevant field")

    if result.get("credibility") not in (
        "high", "medium", "low", "unverified"
    ):
        raise ValueError("Invalid credibility")

    if result.get("importance") not in (
        "high", "medium", "low"
    ):
        raise ValueError("Invalid importance")

    for asset in ("btc", "gold"):
        item = result.get(asset, {})

        if item.get("bias") not in (
            "bullish", "bearish", "neutral"
        ):
            raise ValueError("Invalid AI bias: " + asset)

        confidence = int(item.get("confidence", 0))

        if not 0 <= confidence <= 100:
            raise ValueError("Invalid confidence: " + asset)

        item["confidence"] = confidence
        result[asset] = item

    return result


def scan_and_analyze(state):
    """
    Fetches new news and analyzes it once.
    Returns newly analyzed news.
    Does NOT open trades.
    """

    processed = set(
        state.get("processed_news", [])
    )

    articles = fetch_news()
    decisions = []

    log.info(
        "News scan started. New articles available: %s",
        len(articles)
    )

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
                "News analyzed successfully: %s",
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

    log.info(
        "News scan completed. Successfully analyzed: %s",
        len(decisions)
    )

    return decisions


def get_news_bias(decisions, asset):
    """
    Returns the strongest qualifying news bias.
    asset must be BTC or GOLD.
    """

    key = asset.lower()

    if key not in ("btc", "gold"):
        raise ValueError("Asset must be BTC or GOLD")

    relevant = []

    for item in decisions:
        analysis = item.get("analysis", {})

        if not analysis.get("relevant", False):
            continue

        if analysis.get("credibility") not in (
            "high", "medium"
        ):
            continue

        if analysis.get("importance") not in (
            "high", "medium"
        ):
            continue

        asset_data = analysis.get(key, {})

        bias = asset_data.get("bias")

        try:
            confidence = int(
                asset_data.get("confidence", 0)
            )
        except (ValueError, TypeError):
            continue

        if bias not in (
            "bullish", "bearish", "neutral"
        ):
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
        

#!/usr/bin/env python3
"""Search YouTube, retrieve available captions, and create AI summaries."""
from __future__ import annotations

import json
import os
import re
import sys

# GitHub Actions logs must safely handle Turkish characters in video titles and errors.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import requests
from youtube_transcript_api import YouTubeTranscriptApi

YOUTUBE_API = "https://www.googleapis.com/youtube/v3/search"
OPENAI_API = "https://api.openai.com/v1/responses"


def youtube_search(query: str, limit: int) -> list[dict]:
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise RuntimeError("YOUTUBE_API_KEY GitHub secret is missing.")
    params = {
        "part": "snippet", "q": query, "type": "video",
        "order": "date", "maxResults": max(1, min(limit, 25)),
        "key": key,
    }
    response = requests.get(YOUTUBE_API, params=params, timeout=30)
    if not response.ok:
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except ValueError:
            detail = response.text
        raise RuntimeError(
            f"YouTube Data API HTTP {response.status_code}: {detail}. "
            "Google Cloud Console'da YouTube Data API v3 etkin mi, API key doğru mu "
            "ve anahtar kısıtlamaları GitHub Actions isteklerine izin veriyor mu kontrol edin."
        )
    items = []
    for item in response.json().get("items", []):
        video_id = item["id"]["videoId"]
        snippet = item["snippet"]
        items.append({
            "id": video_id,
            "title": snippet.get("title", "Untitled"),
            "channel": snippet.get("channelTitle", "Unknown channel"),
            "published": snippet.get("publishedAt", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "description": snippet.get("description", ""),
        })
    return items


def get_transcript(video_id: str) -> str:
    api = YouTubeTranscriptApi()
    transcript = api.fetch(video_id, languages=["tr", "en"])
    return "\n".join(part.text for part in transcript)


def ai_summary(video: dict, transcript: str) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY GitHub secret is missing.")
    model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
    content = transcript[:60000] if transcript else (
        "No transcript/captions were available. Use only the video metadata below "
        "and clearly state that a transcript was unavailable."
    )
    prompt = (
        "You are a careful YouTube research assistant. Write the report in Turkish. "
        "Never invent details that are not in the supplied transcript or metadata. "
        "If captions are missing, do not pretend to have watched the video. "
        "Produce: kısa özet, önemli noktalar, çıkarımlar, doğrulanması gereken iddialar, "
        "and 3 suggested follow-up questions.\n\n"
        f"Video title: {video['title']}\nChannel: {video['channel']}\n"
        f"Published: {video['published']}\nURL: {video['url']}\n"
        f"Description: {video['description'][:5000]}\n\nTranscript:\n{content}"
    )
    payload = json.dumps({
        "model": model,
        "input": prompt,
        "max_output_tokens": 1200,
    }).encode()
    req = Request(
        OPENAI_API, data=payload,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=90) as response:
        result = json.loads(response.read().decode())
    texts = [
        block.get("text", "")
        for item in result.get("output", [])
        for block in item.get("content", [])
        if block.get("type") == "output_text"
    ]
    if not texts:
        raise RuntimeError("OpenAI returned no summary text.")
    return "\n".join(texts)


def safe_name(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower()
    return value[:70] or "video"


def main() -> int:
    query = os.environ.get("YOUTUBE_QUERY", "Mimo ve Pofuduk")
    limit = int(os.environ.get("MAX_RESULTS", "5"))
    videos = youtube_search(query, limit)
    if not videos:
        print(f"No videos found for query: {query}")
        return 0

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_dir = Path("reports") / today
    output_dir.mkdir(parents=True, exist_ok=True)
    index = [f"# YouTube Agent Raporu — {today}", "", f"**Arama:** {query}", ""]

    for video in videos:
        print(f"Analyzing: {video['title']}")
        transcript = ""
        transcript_note = "Altyazı alınamadı."
        try:
            transcript = get_transcript(video["id"])
            transcript_note = "Altyazı başarıyla alındı."
        except Exception as exc:
            print(f"Transcript unavailable for {video['id']}: {exc}")

        summary = ai_summary(video, transcript)
        report = (
            f"# {video['title']}\n\n"
            f"- Kanal: {video['channel']}\n"
            f"- Yayın tarihi: {video['published']}\n"
            f"- Video: {video['url']}\n"
            f"- Altyazı durumu: {transcript_note}\n\n"
            f"## Yapay zekâ analizi\n\n{summary}\n"
        )
        filename = f"{safe_name(video['title'])}-{video['id']}.md"
        (output_dir / filename).write_text(report, encoding="utf-8")
        index.append(f"- [{video['title']}]({filename}) — {video['channel']}")

    (output_dir / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"Created {len(videos)} report(s) in {output_dir}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

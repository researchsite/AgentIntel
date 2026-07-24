"""Web scraper: fetches and cleans documentation pages. Caches to disk for 24h."""
import hashlib
import json
import os
import re
import time
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

_CACHE_DIR = "./data/scrape_cache"
_CACHE_TTL = 86400  # 24 hours


def _cache_path(url: str) -> str:
    key = hashlib.md5(url.encode()).hexdigest()
    return os.path.join(_CACHE_DIR, f"{key}.json")


def _load_cache(url: str) -> dict | None:
    path = _cache_path(url)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            entry = json.load(f)
        if time.time() - entry.get("cached_at", 0) < _CACHE_TTL:
            return entry["data"]
    except Exception:
        pass
    return None


def _save_cache(url: str, data: dict):
    os.makedirs(_CACHE_DIR, exist_ok=True)
    path = _cache_path(url)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"cached_at": time.time(), "data": data}, f, ensure_ascii=False)
    except Exception:
        pass


def _clean_text(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip()


def scrape_page(url: str, timeout: int = 15) -> dict:
    """Fetch a URL and return structured content. Returns cached result if fresh."""
    cached = _load_cache(url)
    if cached:
        return cached

    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
    except Exception as exc:
        return {"url": url, "title": "", "content": "", "headings": [], "error": str(exc),
                "code_examples": [], "faqs": [], "word_count": 0}

    soup = BeautifulSoup(resp.text, "lxml")

    for tag in soup.find_all(["nav", "footer", "aside", "script", "style"]):
        tag.decompose()

    title = soup.title.get_text(strip=True) if soup.title else ""

    headings = [
        {"level": int(h.name[1]), "text": h.get_text(strip=True)}
        for h in soup.find_all(["h1", "h2", "h3", "h4"])
    ]

    main = soup.find("main") or soup.find("article") or soup.body
    content = _clean_text(main.get_text(separator="\n")) if main else ""

    code_blocks = [
        code.get_text(strip=True)
        for code in soup.find_all(["code", "pre"])
        if len(code.get_text(strip=True)) > 20
    ]

    faqs = []
    for p in soup.find_all(["p", "li"]):
        text = p.get_text(strip=True)
        if text.endswith("?") and len(text) > 15:
            faqs.append(text)

    result = {
        "url": url,
        "title": title,
        "content": content[:8000],
        "headings": headings,
        "code_examples": code_blocks[:10],
        "faqs": faqs[:10],
        "word_count": len(content.split()),
        "error": None,
    }
    _save_cache(url, result)
    return result


def scrape_pages(urls: list[str], delay: float = 0.3) -> list[dict]:
    """Scrape multiple URLs. Uses cache; only sleeps between uncached fetches."""
    results = []
    for url in urls:
        cached = _load_cache(url)
        if cached:
            results.append(cached)
            continue
        page = scrape_page(url)
        results.append(page)
        if delay > 0:
            time.sleep(delay)
    return results

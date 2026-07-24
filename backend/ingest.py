"""
Ingest Script — Pre-populate disk cache and Actian VectorAI DB with all source URLs.
Run once before the demo so the swarm skips live HTTP fetches entirely.

Usage:
    cd backend
    python ingest.py
"""
import os
import sys
import time

# Ensure backend modules are importable
sys.path.insert(0, os.path.dirname(__file__))

from config import TARGET_URLS, COMPETITOR_URLS
from tools.scraper import scrape_page, _load_cache, _CACHE_DIR
from tools.vectorstore import get_store, _simple_embed
from sponsors.actian import get_actian

ALL_URLS: list[tuple[str, str]] = (
    [(url, "OpenAI") for url in TARGET_URLS]
    + [(url, name) for name, urls in COMPETITOR_URLS.items() for url in urls]
)


def run():
    os.makedirs(_CACHE_DIR, exist_ok=True)
    store = get_store()
    actian = get_actian()

    print(f"\n=== AgentIntel Ingest ===")
    print(f"URLs to ingest: {len(ALL_URLS)}")
    print(f"Cache dir:      {_CACHE_DIR}")
    print(f"Actian:         {'connected' if actian.is_connected else 'offline — skipping Actian'}")
    print()

    for i, (url, source) in enumerate(ALL_URLS, 1):
        cached = _load_cache(url)
        if cached:
            print(f"[{i}/{len(ALL_URLS)}] CACHED  {source:12s}  {url[-60:]}")
            page = cached
        else:
            print(f"[{i}/{len(ALL_URLS)}] FETCH   {source:12s}  {url[-60:]}", end="", flush=True)
            page = scrape_page(url)
            if page["error"]:
                print(f"  FAIL {page['error']}")
                continue
            print(f"  OK {page['word_count']} words")
            time.sleep(0.5)

        # Add to local vector store
        if page.get("content"):
            store.add(
                text=page["content"][:2000],
                metadata={"source": source, "url": url, "title": page.get("title", "")},
            )

        # Add to Actian
        if actian.is_connected:
            actian.store_chunk(
                chunk_id=f"ingest_{source}_{i}",
                source=source,
                url=url,
                title=page.get("title", ""),
                content=page.get("content", ""),
                chunk_type="page",
            )

    print(f"\nOK Local vector store: {store.count} documents")
    if actian.is_connected:
        info = actian.collection_info()
        pts = info.get("points_count", "?")
        print(f"OK Actian collection '{actian._collection}': {pts} points")
    print("\nIngest complete. The swarm will use cached data on next run.\n")


if __name__ == "__main__":
    run()

import logging
import re
import time
from typing import List, Dict, Any
# pyrefly: ignore [missing-import]
from duckduckgo_search import DDGS
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Web Search
# ──────────────────────────────────────────────────────────────────────────────

import urllib.parse

def perform_yahoo_search(query: str, max_results: int = 6) -> List[Dict[str, str]]:
    """
    Scrapes Yahoo Search as a reliable backup when DuckDuckGo fails or is rate-limited.
    """
    import urllib.parse
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }
    try:
        url_query = urllib.parse.quote(query)
        resp = requests.get(f"https://search.yahoo.com/search?q={url_query}", headers=headers, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'html.parser')
        results = soup.find_all('div', class_='algo')
        
        hits = []
        for r in results[:max_results]:
            title_el = r.find('h3', class_='title')
            link_el = r.find('a')
            snippet_el = r.find('div', class_='compText')
            
            title = title_el.get_text().strip() if title_el else 'Web Result'
            raw_url = link_el['href'] if link_el else ''
            snippet = snippet_el.get_text().strip() if snippet_el else ''
            
            # Extract real URL from Yahoo redirect structure
            url = raw_url
            match = re.search(r'/RU=([^/]+)', raw_url)
            if match:
                url = urllib.parse.unquote(match.group(1))
                
            if url:
                hits.append({"title": title, "url": url, "snippet": snippet})
        return hits
    except Exception as e:
        logger.error(f"Yahoo Search fallback failed: {e}")
        return []

def perform_web_search(query: str, max_results: int = 6) -> List[Dict[str, str]]:
    """
    DuckDuckGo text search — falls back to Yahoo Search if DuckDuckGo fails or returns no results.
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        if results:
            return [
                {"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
                for r in results
            ]
    except Exception as e:
        logger.warning(f"Primary search via DuckDuckGo failed: {e}")

    # Fallback to Yahoo Search
    logger.info("Executing Yahoo Search fallback...")
    return perform_yahoo_search(query, max_results=max_results)


# ──────────────────────────────────────────────────────────────────────────────
# Deep Page Scraper
# ──────────────────────────────────────────────────────────────────────────────

_SKIP_TAGS = ["script", "style", "nav", "footer", "header", "aside",
               "noscript", "form", "button", "figure", "figcaption"]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def scrape_webpage(url: str, max_chars: int = 8000) -> str:
    """
    Deep-scrapes a webpage:
      1. Removes boilerplate (nav/footer/script).
      2. Prioritises <article> / <main> / large <p> blocks.
      3. Cleans and returns up to max_chars of dense, readable text.
    """
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=12)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        for tag in soup(_SKIP_TAGS):
            tag.decompose()

        # Prefer semantic content containers
        body = (
            soup.find("article") or
            soup.find("main") or
            soup.find("div", {"id": re.compile(r"content|main|article", re.I)}) or
            soup.find("div", {"class": re.compile(r"content|main|article|post|entry", re.I)}) or
            soup.body
        )
        if body is None:
            return ""

        paragraphs = body.find_all(["p", "li", "h1", "h2", "h3", "h4", "h5", "blockquote"])
        texts = []
        for el in paragraphs:
            t = el.get_text(separator=" ", strip=True)
            if len(t) > 40:          # Skip tiny fragments
                texts.append(t)

        full_text = "\n".join(texts)
        full_text = re.sub(r"\s{3,}", "\n", full_text)
        return full_text[:max_chars]

    except Exception as e:
        logger.warning(f"Could not scrape {url}: {e}")
        return ""


# ──────────────────────────────────────────────────────────────────────────────
# Chunk Builder (RAG-style)
# ──────────────────────────────────────────────────────────────────────────────

def build_research_context(
    topic: str,
    queries: List[str],
    top_pages: int = 4,
    chunk_size: int = 1200,
    log_callback=None
) -> Dict[str, Any]:
    """
    Full RAG-style research pipeline:
      1. Runs each query through DuckDuckGo.
      2. Deduplicates URLs.
      3. Deep-scrapes the top `top_pages` unique URLs.
      4. Splits scraped content into overlapping chunks.
      5. Returns structured context ready for the LLM analyst.
    """
    all_results: List[Dict] = []
    seen_urls: set = set()
    sources: List[Dict] = []

    for q in queries:
        if log_callback:
            log_callback(f"🔍 Searching: \"{q}\"")
        hits = perform_web_search(q, max_results=6)
        for h in hits:
            url = h.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_results.append(h)
                sources.append({"title": h["title"], "url": url})

    # Scrape top N unique pages deeply
    scraped_pages: List[Dict] = []
    scraped_count = 0
    for src in sources:
        if scraped_count >= top_pages:
            break
        url = src["url"]
        if log_callback:
            log_callback(f"📄 Deep-scraping: {src['title'][:55]}…")
        content = scrape_webpage(url, max_chars=8000)
        if len(content) > 200:      # Only include pages with real content
            scraped_pages.append({"title": src["title"], "url": url, "content": content})
            scraped_count += 1
        else:
            if log_callback:
                log_callback(f"   ⚠️ Skipped (too little content): {url[:60]}")

    # Build chunks with 15% overlap for context continuity
    chunks: List[str] = []
    overlap = chunk_size // 7
    for page in scraped_pages:
        raw = page["content"]
        prefix = f"[Source: {page['title']}]\n"
        start = 0
        while start < len(raw):
            end = start + chunk_size
            chunk = prefix + raw[start:end]
            chunks.append(chunk)
            start += chunk_size - overlap

    if log_callback:
        log_callback(
            f"✅ Research complete — {scraped_count} pages scraped, "
            f"{len(chunks)} knowledge chunks built."
        )

    # Also keep the raw search snippets for the analyst as a fallback
    search_snippets = "\n\n".join(
        f"Result: {r['title']}\nURL: {r['url']}\nSnippet: {r['snippet']}"
        for r in all_results[:12]
    )

    return {
        "topic": topic,
        "sources": sources,
        "search_results": all_results,
        "scraped_pages": scraped_pages,
        "chunks": chunks,
        "search_snippets": search_snippets,
    }

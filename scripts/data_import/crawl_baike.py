"""Crawl Baidu Baike pages and extract content as Markdown."""
import re
import time
import urllib.request
import urllib.parse
from pathlib import Path

TOPICS = [
    ("西湖", "杭州西湖"),
    ("苏东坡", "苏轼"),
    ("灵隐寺", "杭州灵隐寺"),
    ("杭州", "杭州市"),
    ("雷峰塔", "杭州雷峰塔"),
    ("岳飞", "岳飞"),
    ("杭州西湖十景", "西湖十景"),
    ("杭州旅游", "杭州旅游"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

OUTPUT_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "kb_docs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def crawl_baike(keyword: str, search_word: str) -> str | None:
    """Try to fetch a Baidu Baike page for keyword."""
    encoded = urllib.parse.quote(search_word)
    url = f"https://baike.baidu.com/item/{encoded}"

    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  FAILED: {keyword} ({search_word}) - {e}")
        return None

    # Extract title
    title_m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.DOTALL)
    title = re.sub(r'<[^>]+>', '', title_m.group(1)).strip() if title_m else keyword

    # Extract main content paragraphs
    paras = re.findall(r'<div[^>]*class="para[^"]*"[^>]*>(.*?)</div>', html, re.DOTALL)
    if not paras:
        paras = re.findall(r'<div[^>]*class="para[^"]*"[^>]*>(.*?)</div>', html, re.DOTALL)

    # Fallback: try to get any text content
    if not paras:
        body = re.search(r'<div[^>]*class="main-content[^"]*"[^>]*>(.*?)</div>', html, re.DOTALL)
        if body:
            paras = [body.group(1)]
        else:
            # Just extract all text from body
            body_m = re.search(r'<body[^>]*>(.*?)</body>', html, re.DOTALL)
            if body_m:
                text = re.sub(r'<script[^>]*>.*?</script>', '', body_m.group(1), flags=re.DOTALL)
                text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
                text = re.sub(r'<[^>]+>', '\n', text)
                text = re.sub(r'\n{3,}', '\n\n', text)
                # Only take first 3000 chars
                paras = [text[:3000]]

    lines = [f"# {title}\n"]
    for p in paras[:30]:
        text = re.sub(r'<a[^>]*>', '', p)
        text = re.sub(r'</a>', '', text)
        text = re.sub(r'<sup[^>]*>.*?</sup>', '', text)
        text = re.sub(r'<[^>]+>', '', text)
        text = text.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
        text = text.strip()
        if len(text) > 30 and not text.startswith("参考"):
            lines.append(f"{text}\n")

    if len(lines) < 3:
        print(f"  SKIP: {keyword} - too little content")
        return None

    content = "\n".join(lines)
    filename = keyword + ".md"
    filepath = OUTPUT_DIR / filename
    filepath.write_text(content, encoding="utf-8")
    print(f"  SAVED: {filename} ({len(content)} chars)")
    return str(filepath)


def main():
    results = []
    for keyword, search_word in TOPICS:
        print(f"Crawling: {keyword} ({search_word})...")
        path = crawl_baike(keyword, search_word)
        if path:
            results.append((keyword, path))
        time.sleep(2)  # Rate limiting

    print(f"\nCrawled {len(results)}/{len(TOPICS)} articles:")
    for kw, p in results:
        print(f"  {kw}: {p}")


if __name__ == "__main__":
    main()

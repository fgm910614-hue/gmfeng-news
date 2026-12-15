"""Optional publisher discovery. One batched search per collection."""
import hashlib
import json
import os
import re
import urllib.request
from urllib.parse import urlsplit

QUERIES = [
    "Top international breaking news today diplomacy world leaders elections",
    "Major global business markets economic news today",
    "中国 香港 亚洲 今日重大社会经济新闻",
    "AI technology science major announcements today",
    "Africa Latin America Middle East top regional news today",
]


def discover():
    key = os.getenv("PERPLEXITY_API_KEY", "").strip()
    if not key:
        return []
    request = urllib.request.Request(
        "https://api.perplexity.ai/search",
        data=json.dumps(dict(query=QUERIES, search_recency_filter="day",
                             max_results=20, max_tokens_per_page=256)).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    items = []
    try:
        # Never forward authorization on redirects.
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(request, timeout=20) as response:
            results = json.loads(response.read(2000000))["results"]
        for result in results:
            if not isinstance(result, dict):
                continue
            url = str(result.get("url") or "").strip()
            title = str(result.get("title") or "").strip()
            published = result.get("date")
            try:
                page = urlsplit(url)
                host = (page.hostname or "").removeprefix("www.")
                if (page.scheme != "https" or page.netloc.lower() != page.hostname
                        or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host)
                        or host == "perplexity.ai" or host.endswith(".perplexity.ai")
                        or not page.path.strip("/") or not title or not isinstance(published,str)):
                    continue
            except ValueError:
                continue
            items.append(dict(id=hashlib.sha256(url.encode()).hexdigest()[:20],
                              title=title, url=url, source=host, category="全球",
                              published=published, summary="", image="",
                              discovered_by="Perplexity Search"))
    except Exception as error:
        print("Perplexity search unavailable:", type(error).__name__, getattr(error,"code",""))
    return items


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

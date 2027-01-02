
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GMFENG NEWS - Stable RSS Collector
No OpenAI API required.
Output: site/data/news.json
"""

import datetime as dt
import difflib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from perplexity_news import discover
from prepare_edition import prepare_edition, correct_names
from collector_core import FEEDS, fetch_feed, score as fallback_score
from translate_news import translate_items, ready
from news_quality import editorial_score, region_for, topic_for, deduplicate, attach_coverage


# ========== 基础配置 ==========

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "site" / "data" / "news.json"

MAX_ITEMS = 50
MAX_AGE_HOURS = 36
MIN_ITEMS = 10
MIN_SUCCESSFUL_FEEDS = 2

NOW = dt.datetime.now(dt.timezone.utc)


# ========== 通用工具 ==========

def parse_date(value):
    """将新闻发布时间转换为 UTC。"""
    if isinstance(value, dt.datetime):
        published = value
    elif isinstance(value, (int, float)):
        published = dt.datetime.fromtimestamp(
            value, tz=dt.timezone.utc
        )
    else:
        text = str(value or "").strip()
        if not text:
            return None

        try:
            published = dt.datetime.fromisoformat(
                text.replace("Z", "+00:00")
            )
        except ValueError:
            return None

    if published.tzinfo is None:
        published = published.replace(tzinfo=dt.timezone.utc)

    return published.astimezone(dt.timezone.utc)


def normalize_title(title):
    """标准化标题，用于去重。"""
    text = str(title or "").lower()
    text = re.sub(
        r"\b(breaking|live|update|exclusive|latest)\b",
        " ",
        text
    )
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def canonical_url(url):
    """移除常见追踪参数，保留原始新闻地址。"""
    try:
        parts = urlsplit(str(url or "").strip())
        if parts.scheme not in ("http", "https"):
            return ""

        query = [
            (key, value)
            for key, value in parse_qsl(
                parts.query, keep_blank_values=True
            )
            if not key.lower().startswith("utm_")
            and key.lower() not in (
                "fbclid", "gclid", "mc_cid", "mc_eid"
            )
        ]

        return urlunsplit((
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/") or "/",
            urlencode(query),
            ""
        ))
    except Exception:
        return ""


def is_duplicate(item, selected):
    """按链接和标题相似度去重。"""
    title = normalize_title(item.get("title"))
    url = canonical_url(item.get("url"))

    for other in selected:
        other_url = canonical_url(other.get("url"))
        other_title = normalize_title(other.get("title"))

        if url and url == other_url:
            return True

        if title and title == other_title:
            return True

        if len(title) >= 20 and len(other_title) >= 20:
            similarity = difflib.SequenceMatcher(
                None, title, other_title
            ).ratio()

            if similarity >= 0.79:
                return True

    return False


def calculate_score(item):
    """使用 collector_core.py 的原有评分规则。"""
    try:
        result = fallback_score(item)

        if isinstance(result, (list, tuple)):
            value = result[0]
            reason = result[1] if len(result) > 1 else ""
        else:
            value = result
            reason = ""

        value = round(
            max(0.0, min(10.0, float(value))), 1
        )

        return value, str(reason or "规则辅助评分")

    except Exception as exc:
        print(
            "WARNING: scoring failed:",
            str(exc)[:150],
            flush=True
        )
        return 5.0, "基础评分，需人工判断"


def read_previous():
    """读取上一版新闻，供异常检查使用。"""
    if not OUTPUT.exists():
        return None

    try:
        with OUTPUT.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, dict) and isinstance(
            data.get("items"), list
        ):
            return data
    except Exception as exc:
        print(
            "WARNING: previous JSON unreadable:",
            str(exc)[:150],
            flush=True
        )

    return None


def save_json(data):
    """原子写入，避免生成一半的 JSON 文件。"""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_path = tempfile.mkstemp(
        prefix="news_",
        suffix=".tmp",
        dir=str(OUTPUT.parent)
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=2
            )
            file.write("\n")

        os.replace(temp_path, OUTPUT)

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


# ========== 地域平衡（软目标，不降低新闻质量门槛） ==========

# 目标：50 条时中国约 12、亚洲其他地区约 13，其余全球约 25。
# 某区域不足时自动回填其他地区；这不是实际地域的强制配额。
REGION_TARGETS = {"中国": 10, "亚洲": 10, "欧洲": 9, "美洲": 9, "中东非洲": 8, "大洋洲": 4}
REGION_PATTERNS = [
 ("中国", r"中国|大陆|香港|澳门|台湾|深圳|北京|上海|China|Chinese|Hong Kong|Macau|Taiwan|Beijing|Shanghai|Shenzhen"),
 ("亚洲", r"亚洲|日本|韩国|印度|新加坡|越南|泰国|印尼|菲律宾|马来西亚|巴基斯坦|Japan|Korea|India|Singapore|Vietnam|Thailand|Indonesia|Philippines|Malaysia|Pakistan|Asia"),
 ("欧洲", r"欧洲|英国|法国|德国|意大利|西班牙|乌克兰|俄罗斯|欧盟|Europe|Britain|UK|France|Germany|Italy|Spain|Ukraine|Russia|European Union"),
 ("美洲", r"美国|加拿大|墨西哥|巴西|阿根廷|美国总统|美洲|United States|U\.S\.|USA|Canada|Mexico|Brazil|Argentina|Latin America|White House"),
 ("中东非洲", r"中东|非洲|以色列|加沙|伊朗|沙特|埃及|尼日利亚|南非|Middle East|Africa|Israel|Gaza|Iran|Saudi|Egypt|Nigeria|South Africa"),
 ("大洋洲", r"澳大利亚|新西兰|大洋洲|Australia|New Zealand|Oceania"),
]
REGION_PATTERNS = [(region,re.compile(pattern,re.I)) for region,pattern in REGION_PATTERNS]
REGIONAL_FEED_CATEGORIES = set(REGION_TARGETS)

def news_region(item):
    return region_for(item)[0]


FEED_REGISTRY = json.loads((ROOT / 'feeds.json').read_text(encoding='utf8'))['feeds']
SOURCE_LENS = {f['name']: f.get('lens') for f in FEED_REGISTRY}

FINTECH_DESKS = {f["name"] for f in FEED_REGISTRY if f.get("focus") == "fintech"}
FINTECH_TOPICS = [
    ('安全与权益', r'\b(?:payment|banking|bank|credit card|upi|fintech|crypto|wallet|wire transfer|atm|debit card|online banking)\b.{0,50}\b(?:fraud|scams?|breach|hacks?|phishing|theft|refunds?|outage|penalty|fined)\b|(?:支付|银行卡|网银|数字钱包).{0,14}(?:盗刷|诈骗|泄露|故障|赔偿)'),
    ('支付', r'\b(?:digital payments?|instant payments?|cross[- ]border payments?|payments? (?:systems?|networks?|processors?|gateways?)|mobile money|digital wallets?|remittances?|real.time payments?|upi|pix(?: payments?)?|pagamentos? (?:instantâneos?|digitais|eletrônicos?)|sistema de pagamentos|carteiras? digitais|swift payments?|paynow|alipay|apple pay|google pay|wechat pay|paypal|stripe)\b|移动支付|跨境支付|数字支付|支付宝|微信支付|支付清算'),
    ('信贷与银行', r'\b(?:open banking|digital banks?|digital banking|neobanks?|mobile banking|embedded finance|online lending|digital lending|buy now.pay later|bnpl|credit scoring|banking as a service|bancos? digitais|crédito digital|ai (?:in|for) banking)\b|开放银行|数字银行|数字信贷|智能风控|先买后付|网络借贷'),
    ('数字货币', r'\b(?:stablecoins?|cbdcs?|drex|moedas? digitais|digital (?:euro|yuan|rupee|currenc(?:y|ies))|tokeni[sz]ed (?:assets?|deposits?|bonds?)|crypto (?:regulation|licen[cs]ing|custody))\b|数字人民币|稳定币|央行数字货币|资产代币化'),
    ('金融技术', r'\b(?:fintechs?|insurtech|regtech|wealthtech|robo.advisors?)\b|金融科技|保险科技|监管科技|智能投顾'),
]
FINTECH_TOPICS = [(k,re.compile(v,re.I)) for k,v in FINTECH_TOPICS]
PROMOTION = re.compile(r'\b(?:sponsored|advertorial|promo code|price prediction|webinar|press release|giveaway|(?:top|best) (?:\d+|five|ten)|roundup|year in review)\b|价格预测|推广合作',re.I)

def fintech_angle(item):
    title = item['title']
    if PROMOTION.search(title):
        return None
    if re.search(r'\b(?:fraud|scams?|breach|phishing|fraudes?|golpes?)\b', title, re.I) and re.search(r'\b(?:pix|banking|upi|payments?|bank accounts?|wire transfers?|debit cards?|credit cards?|digital wallets?)\b', title, re.I):
        return '安全与权益'
    for angle, pattern in FINTECH_TOPICS:
        if pattern.search(title):
            return angle
    return None


DIVERSITY_TARGETS = {'地方与区域': 9, '调查报道': 4, '专业媒体': 6}

def priority_score(item):
    hours = max(0,(NOW-parse_date(item['published'])).total_seconds()/3600)
    return item['score'] - max(0,hours-3)*0.12

def balanced_pick(items, limit):
    """先按地区软目标择优，再以全局最高分填满剩余位置。"""
    pools = {region: [] for region in REGION_TARGETS}
    pools["其他"] = []
    for item in items:
        region = news_region(item)
        item["region"] = region
        pools[region].append(item)
    # Reserve a few places for major developments before filling regional targets.
    # Keep several angles but avoid displacing other regions with one breaking story.
    def cuba(row):
        return re.search(r'\bcuba(?:n)?\b|havana|la habana|古巴|哈瓦那',row['title'],re.I)
    chosen = []
    lead_hosts = set()
    for row in items:
        host = (urlsplit(row['url']).hostname or '').removeprefix('www.')
        if host in lead_hosts:continue
        if len(chosen)>=min(5,limit):break
        if cuba(row) and sum(bool(cuba(x)) for x in chosen)>=2:continue
        chosen.append(row)
        lead_hosts.add(host)
    if any(cuba(x) for x in chosen) and len(chosen)<limit:
        local=next((x for x in items if x not in chosen and cuba(x) and x['source'] in {'哈瓦那时报 Havana Times','古巴 14ymedio','古巴 Diario de Cuba'} and priority_score(x)>=5),None)
        if local:chosen.append(local)
    from collections import Counter

    def publisher(item):
        domain = (urlsplit(item["url"]).hostname or "").removeprefix("www.")
        for brand in ("bbc.co.uk", "bbc.com", "chinanews.com.cn", "chinanews.com",
                      "theguardian.com", "pbs.org", "abcnews.go.com", "abcnews.com"):
            if domain == brand or domain.endswith("." + brand):
                return brand.split(".")[0]
        return domain or item["source"]

    counts = Counter(map(publisher, chosen))
    lenses = Counter(SOURCE_LENS.get(x['source']) for x in chosen)
    used = {id(item) for item in chosen}

    def fill(pool, slots):
        # Prefer another newsroom for comparable stories; never discard a major lead.
        remaining = [x for x in pool if id(x) not in used]
        for _ in range(min(slots, limit - len(chosen), len(remaining))):
            def priority(x):
                repeats = counts[publisher(x)]
                lens = SOURCE_LENS.get(x['source'])
                # Only break close contests; never change the displayed score.
                bonus = 0.65 if not repeats and lenses[lens] < DIVERSITY_TARGETS.get(lens, 0) else 0
                saturation = 5 if cuba(x) and sum(bool(cuba(y)) for y in chosen)>=6 else 0
                return (priority_score(x) - saturation + bonus - min(3, 1.05 * repeats), -repeats, x["published"])
            story = max(remaining, key=priority)
            remaining.remove(story)
            counts[publisher(story)] += 1
            lenses[SOURCE_LENS.get(story['source'])] += 1
            chosen.append(story)
            used.add(id(story))

    # Give qualified investigations and specialist desks a chance before regional slots fill.
    for lens in ('调查报道','专业媒体'):
        pool = [x for x in items if SOURCE_LENS.get(x['source'])==lens and priority_score(x)>=5.5]
        fill(pool, max(0, 2-lenses[lens]))
    # A soft target, never a ceiling. Preserve the lead, score and 36-hour window.
    angles = {a for x in chosen if (a := fintech_angle(x))}
    need = min(3, limit // 15) - sum(bool(fintech_angle(x)) for x in chosen)
    for _ in range(need):
        eligible = [(x, fintech_angle(x)) for x in items if id(x) not in used
                    and not counts[publisher(x)] and x['score'] >= 5 and priority_score(x) >= 2.5]
        options = [(x,a) for x,a in eligible if a and a not in angles]
        if not options or len(chosen) >= limit:
            break
        regions = {x["region"] for x in chosen if fintech_angle(x)}
        story, angle = max(options, key=lambda pair: priority_score(pair[0])
                           + (0.8 if pair[0]["region"] not in regions else 0))
        fill([story], 1)
        angles.add(angle)

    for region, target in REGION_TARGETS.items():
        fill(pools[region], target - sum(x["region"] == region for x in chosen))
    fill(items, limit - len(chosen))
    # 页面仍按评分和时间展示，不按地区分块。
    chosen.sort(key=lambda item: (priority_score(item), item["published"]), reverse=True)
    return chosen


# ========== 新闻采集主程序 ==========

def main():
    print("========== GMFENG NEWS / RSS MODE ==========")
    print("Started:", NOW.isoformat())
    print("Offline translation:", "Argos Translate (no API key)")
    print(flush=True)

    previous = read_previous()

    all_items = []
    errors = []
    successful_feeds = 0

    # 1. 采集 RSS
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = [(name, pool.submit(fetch_feed, name, category, url))
                for name, category, url in FEEDS]
        for name, job in jobs:
            try:
                results = list(job.result() or [])
                if not results:
                    raise ValueError("No usable articles")
                all_items.extend(results)
                successful_feeds += 1
                print("OK:", name, "items:", len(results), flush=True)
            except Exception as exc:
                message = f"{name}: {type(exc).__name__}: {exc}"
                errors.append(message[:250])
                print("WARNING:", message[:250], flush=True)

    print(
        "RSS collection:",
        successful_feeds,
        "feeds,",
        len(all_items),
        "items",
        flush=True
    )

    if successful_feeds < MIN_SUCCESSFUL_FEEDS:
        raise RuntimeError(
            "Too few successful RSS feeds. "
            "Previous site data preserved."
        )

    seen_urls = {canonical_url(row["url"]) for row in all_items if row.get("url")}
    for row in discover():
        link = canonical_url(row["url"])
        if link and link not in seen_urls:
            all_items.append(row)
            seen_urls.add(link)

    # 2. 过滤无效及过期新闻
    candidates = []

    for raw in all_items:
        if not isinstance(raw, dict):
            continue

        item = dict(raw)

        title = str(item.get("title") or "").strip()
        summary = str(
            item.get("summary")
            or item.get("description")
            or ""
        ).strip()

        url = str(item.get("url") or "").strip()

        published = parse_date(
            item.get("published")
            or item.get("pubDate")
            or item.get("date")
        )

        if not title or not url or published is None:
            continue

        if not canonical_url(url):
            continue

        age_hours = (
            NOW - published
        ).total_seconds() / 3600

        if not -0.08 <= age_hours <= MAX_AGE_HOURS:
            continue

        item["title"] = title
        item["summary"] = summary
        item["url"] = url
        item["published"] = published.isoformat()

        item["source"] = str(
            item.get("source") or "未知来源"
        )

        item["category"] = str(
            item.get("category") or "综合"
        )

        if item['source'] in FINTECH_DESKS and not fintech_angle(item):
            continue
        item["score"], item["reason"] = editorial_score(item)
        item["topic"] = topic_for(item)
        item["region_confidence"] = region_for(item)[1]

        candidates.append(item)

    print(
        "Valid recent candidates:",
        len(candidates),
        flush=True
    )

    # 3. 高置信度跨媒体事件去重；保留分数最高的代表报道。
    candidates.sort(key=lambda item: (priority_score(item), item["published"]), reverse=True)
    selected, dedup_stats = deduplicate(candidates)
    print("After deduplication:", len(selected), flush=True)
    print("Deduplication reasons:", dedup_stats, flush=True)

    # 4. 选取最多 50 条
    final_items = balanced_pick(selected, MAX_ITEMS)
    region_counts = {region: sum(x["region"] == region for x in final_items) for region in REGION_TARGETS}
    region_counts["其他"] = sum(x["region"] == "其他" for x in final_items)
    print("Region distribution:", region_counts, flush=True)

    if len(final_items) < MIN_ITEMS:
        raise RuntimeError(
            f"Only {len(final_items)} valid articles. "
            "Previous site data preserved."
        )

    # 5. 可选中文翻译；失败时保留英文原文，不影响发布。
    translated_count, translation_errors, translation_chars = translate_items(
        final_items, previous
    )
    print("Translation chars submitted:", translation_chars, flush=True)
    for message in translation_errors:
        print("WARNING:", message, flush=True)

    final_items = [x for x in final_items if ready(x)]
    if len(final_items) < 30:
        # Keep fresh translated stories during a partial outage, without redating cached ones.
        urls = {x['url'] for x in final_items}
        if len(final_items) >= MIN_ITEMS:
            for x in previous.get('items', []):
                if len(final_items) >= 30: break
                if x['url'] not in urls and ready(x) and 0 <= (NOW-parse_date(x['published'])).total_seconds() <= 86400:
                    final_items.append(x)
                    urls.add(x['url'])
    if len(final_items) < 30:
        raise RuntimeError("Too few Chinese articles; preserving previous edition")
    region_counts = {r:sum(x["region"]==r for x in final_items) for r in [*REGION_TARGETS,"其他"]}

    # 6. 输出网站数据
    sources = {
        item["source"] for item in final_items
    }

    payload = {
        "items": final_items,
        "last_refresh": NOW.isoformat(),
        "last_success": NOW.isoformat(),
        "total_candidates": len(all_items),
        "deduplicated_candidates": len(selected),
        "published_count": len(final_items),
        "translated_count": translated_count,
        "translation_characters": translation_chars,
        "translation_errors": translation_errors,
        "source_count": len(sources),
        "region_counts": region_counts,
        "deduplication_stats": dedup_stats,
        "quality_version": "editorial-rules-v1",
        "mode": "RSS 自动采集 + Argos 离线中文翻译",
        "scoring": "可解释的公共事件优先级规则，非事实可信度评级；不使用付费 AI",
        "feed_errors": errors,
        "configured_feeds": len(FEEDS),
        "successful_feeds": successful_feeds
    }

    prepare_edition(final_items, ROOT / "site", NOW.date().isoformat())
    extra = attach_coverage(final_items, candidates)
    if extra:
        translate_items(extra[:60], previous)
    for item in final_items:
        for entry in item.get("coverage", []):
            report=entry["report"]
            if report.get("title_zh"):
                report["title_zh"]=correct_names(report.get("title"), report["title_zh"])
    from editorial_checks import review
    for item in final_items:
        review(item)
        for entry in item.get("coverage", []):
            review(entry["report"])
    save_json(payload)

    print()
    print("========== UPDATE SUCCESS ==========")
    print("Published:", len(final_items))
    print("Translated:", payload["translated_count"])
    print("Sources:", len(sources))
    print("Feed errors:", len(errors))
    print("Last refresh:", payload["last_refresh"])
    print("Output:", OUTPUT)
    print("====================================")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(
            "ERROR:",
            type(exc).__name__,
            str(exc),
            file=sys.stderr,
            flush=True
        )
        sys.exit(1)

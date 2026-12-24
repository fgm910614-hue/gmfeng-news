"""Polish known names and keep a bounded set of first-party lead image copies."""
import hashlib
import io
import re
import urllib.request
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit, urljoin

from PIL import Image, ImageOps

IMAGE_HOSTS = {
    "s.france24.com", "i.guim.co.uk", "ichef.bbci.co.uk", "i.dawn.com",
    "cdn.i-scmp.com", "cdn.arstechnica.net", "dam.mediacorp.sg",
    "live-production.wcms.abc-cdn.net.au", "www.aljazeera.com",
}

ARTICLE_HOSTS = set([
    "theconversation.com",
    "www.straitstimes.com",
    "www.rnz.co.nz",
    "www.riotimesonline.com",
    "www.euronews.com",
    "www.cbsnews.com",
    "economynext.com",
    "news.rthk.hk",
    "www.dailymaverick.co.za",
    "timesca.com",
    "www.aljazeera.com"
])
IMAGE_HOSTS.update([
    "s.abcnews.com",
    "assets.kyivindependent.com",
    "www.tbsnews.net",
    "www.thenationalnews.com",
    "cdn.dailymaverick.co.za",
    "i0.wp.com",
    "images.gmanews.tv",
    "www.irishtimes.com",
    "www.malaymail.com",
    "www.jamaicaobserver.com",
    "newsimg.koreatimes.co.kr",
    "img.antaranews.com",
    "www.japantimes.co.jp",
    "worldimg.kbs.co.kr",
    "variety.com",
    "theconversation.com",
    "www.straitstimes.com",
    "www.rnz.co.nz",
    "www.riotimesonline.com",
    "www.euronews.com",
    "www.cbsnews.com",
    "economynext.com",
    "news.rthk.hk",
    "www.dailymaverick.co.za",
    "timesca.com",
    "www.aljazeera.com",
    "images.theconversation.com",
    "cassette.sphdigital.com.sg",
    "static.euronews.com", "images.euronews.com", "newsstatic.rthk.hk",
    "assets3.cbsnewsstatic.com",
    "media.rnztools.nz"
])


ARTICLE_HOSTS.update({
    "www.middleeasteye.net","hongkongfp.com","www.dw.com","www.cnbc.com",
    "www.cna.com.tw","www.al-monitor.com","www.npr.org","buenosairesherald.com",
    "mexiconewsdaily.com","www.dawn.com","www.chinanews.com.cn","www.inmediahk.net",
    "www.rapporteur.com","www.ft.com","www.lemonde.fr","www.yna.co.kr"
})
ARTICLE_HOSTS.update(['fortune.com', 'www.carbonbrief.org', 'hongkongfp.com', 'www.washingtonpost.com', 'www.plenglish.com', 'www.news.gov.hk', 'www.billboard.com', 'deadline.com', 'globalnews.ca'])
IMAGE_HOSTS.update(['fortune.com', 'www.carbonbrief.org', 'hongkongfp.com', 'www.washingtonpost.com', 'www.plenglish.com', 'www.news.gov.hk', 'www.billboard.com', 'deadline.com', 'globalnews.ca', 's.rfi.fr', 'assets.maestronewsroom.com', 'imgs.mongabay.com', 'images.english.elpais.com', 'images.thediplomat.com', 'www.rapporteur.com'])
ARTICLE_HOSTS.update({
    'asiapacificreport.nz','egyptianstreets.com','english.khabarhub.com','insideclimatenews.org',
    'japantoday.com','kffhealthnews.org','news.err.ee','news.sky.com','newsroompanama.com',
    'notesfrompoland.com','reason.com','responsiblestatecraft.org','thebulrushes.com',
    'themarkup.org','undark.org','www.canarymedia.com','www.caribbeanlife.com',
    'www.chemistryworld.com','www.courthousenews.com','www.csmonitor.com','www.dabangasudan.org',
    'www.foreignaffairs.com','www.hcn.org','www.ipsnews.net','www.lowyinstitute.org',
    'www.nasaspaceflight.com','www.nationalobserver.com','www.occrp.org','www.poynter.org',
    'www.sarawakreport.org','www.scientificamerican.com','www.sixthtone.com','www.smithsonianmag.com',
    'www.spiegel.de','www.statnews.com','www.theeastafrican.co.ke','www.theelephant.info',
    'www.thehindu.com','www.thejournal.ie','www.vox.com','www.wired.com',
})
ARTICLE_HOSTS.update({'amwaj.media','finance.technews.tw','technews.tw','english.onlinekhabar.com','www.hollywoodreporter.com'})
ARTICLE_HOSTS.update({'en.mercopress.com','www.fbcnews.com.fj','dialogue.earth','www.channelstv.com','www.pbs.org','www.cbc.ca','asiatimes.com','www.premiumtimesng.com'})
IMAGE_HOSTS.update({'s.err.ee','i.cbc.ca','d3i6fh83elv35t.cloudfront.net','d2eehagpk5cl65.cloudfront.net'})
IMAGE_HOSTS.update(ARTICLE_HOSTS)
IMAGE_HOSTS.update({
    'www.datocms-assets.com','media.wired.com','assets2.cbsnewsstatic.com',
    'assets4.cbsnewsstatic.com','assets5.cbsnewsstatic.com','assets6.cbsnewsstatic.com',
    'assets7.cbsnewsstatic.com','assets8.cbsnewsstatic.com','assets9.cbsnewsstatic.com',
    'www.postcourier.com.pg','th-i.thgim.com','media.freemalaysiatoday.com',
    'c2.thejournal.ie','platform.vox.com','cf-images.assettype.com','img.technews.tw',
    'www.hollywoodreporter.com','images.onlinekhabar.com',
})
IMAGE_HOSTS.update({
    "images.ft.com","ic-cdn.flipboard.com","static.dw.com","img.lemde.fr","meduza.io",
    "www.middleeastmonitor.com","static.themoscowtimes.com","fotos.perfil.com",
    "balkaninsight.com","ticotimes.net","chinadigitaltimes.net","global.unitednations.entermediadb.net",
    "media.nepalitimes.com","images.wsj.net","media.npr.org","imgcdn.cna.com.tw",
    "assets1.cbsnewsstatic.com","img4.yna.co.kr","img.yna.co.kr","image.cnbcfm.com",
    "i2.chinanews.com.cn","i.dawn.com","i1.wp.com","i2.wp.com"
})

def article_thumbnail(article, directory, day):
    """Try share metadata, then article photos and video posters from known publishers, without redirects."""
    try:
        page = urlsplit(article)
        if page.scheme != "https" or page.netloc not in ARTICLE_HOSTS:
            return None
        request = urllib.request.Request(article, headers={"User-Agent": "GMFENG News/1.0"})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=12) as response:
            parser = SharePhoto()
            html = response.read(1_500_000).decode("utf-8", errors="replace")
            parser.feed(html)
            if page.netloc == 'www.cbsnews.com':
                parser.posters.extend(re.findall(r'https://assets[0-9]+[.]cbsnewsstatic[.]com/[^"<> ]+?[.]jpg',html))
        seen = set()
        for src in [parser.url, *parser.photos, *parser.posters]:
            if not src:
                continue
            try:
                url = urljoin(article, re.sub("^http:", "https:", src.strip(), flags=re.I))
                if url in seen or urlsplit(url).hostname not in IMAGE_HOSTS:
                    continue
            except ValueError:
                continue
            seen.add(url)
            photo = cache_photo(url, directory, day, thumbnail=False)
            if photo or len(seen) >= 4:
                return photo
    except Exception as exc:
        print("Share image unavailable:", type(exc).__name__)
    return None


HEADLINES = {
    "Jensen Huang resigns as Nvidia CEO after mounting scandals": "黄仁勋辞任英伟达首席执行官",
    "Jensen Huang resigns as Nvidia CEO after alleged affairs": "黄仁勋辞任英伟达首席执行官",
    "Jensen Huang steps down as Nvidia CEO after reports of extramarital affairs": "黄仁勋辞任英伟达首席执行官",
    "Nvidia CEO Jensen Huang resigns after revelations on extramarital affairs": "黄仁勋辞任英伟达首席执行官",
    "Nvidia董事會宣佈黃仁勳辭任執行長": "英伟达董事会宣布黄仁勋辞任首席执行官",
    "Who is Nvidia interim CEO Colette Kress?": "英伟达临时首席执行官科莱特·克雷斯是谁？",
    "Jensen Huang’s departure may signal tighter US controls on AI chip exports to China": "黄仁勋离任后，美国会收紧对华 AI 芯片出口管制吗？",
    "Nvidia’s hunt for Jensen Huang’s successor: insiders, rivals and a Trump pick": "谁会接替黄仁勋？英伟达继任人选引发讨论",
    "黃仁勳辭輝達執行長 川普喊話：庫克應接任": "特朗普谈英伟达接班人选，称库克应接任",
    "Nvidia’s Huang ousted by board in move that roils AI economy": "黄仁勋离任，英伟达管理层变动波及 AI 产业",
}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class SharePhoto(HTMLParser):
    def __init__(self):
        super().__init__()
        self.url = ""

        self.photos = []
        self.posters = []
        self.stack = []

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        label = " ".join(values.get(k) or "" for k in ("class", "id", "itemprop")).lower()
        body, blocked = self.stack[-1][1:] if self.stack else (False, False)
        body = body or tag == "article" or bool(set(label.split()) & {
            "left_zw", "articlebody", "article-body", "entry-content",
            "post-content", "article-content", "wp-post-image"})
        blocked = blocked or tag in ("nav", "aside", "footer", "header") or re.search(
            r"related|recommend|promo|avatar|share|advert|banner|logo|qrcode|(?:^|[-_ ])ads?(?:$|[-_ ])", label)
        if tag not in "area base br col embed hr img input link meta param source track wbr".split():
            self.stack.append((tag, body, blocked))
        if body and not blocked:
            if tag == "img":
                for key in ("data-original", "data-src", "data-lazy-src", "src"):
                    src = values.get(key)
                    if src and not re.search(r"^data:|logo|avatar|qrcode|placeholder|banner|spacer", src, re.I):
                        self.photos.append(src)
            elif tag == "video" and values.get("poster"):
                self.posters.append(values["poster"])
        if tag == "meta":
            if (values.get("property") == "og:image" or (not self.url and values.get("name") in ("twitter:image","twitter:image:src"))):
                self.url = values.get("content") or ""


def guardian_photo(article, thumbnail):
    """Use the publisher's signed share image only when it shows the same photograph."""
    try:
        page = urlsplit(article)
        small = urlsplit(thumbnail)
        if (page.scheme != "https" or page.netloc != "www.theguardian.com"
                or small.netloc != "i.guim.co.uk"):
            return None
        request = urllib.request.Request(article, headers={"User-Agent": "GMFENG News/1.0"})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=12) as response:
            parser = SharePhoto()
            parser.feed(response.read(800_000).decode("utf-8", errors="replace"))
        large = urlsplit(parser.url)
        photo_id = re.match(r"^/img/media/[0-9a-f]{40}/", small.path)
        if (photo_id and large.scheme == "https" and large.netloc == small.netloc
                and large.path.startswith(photo_id.group())):
            return parser.url
    except (OSError, ValueError):
        pass
    return None


def cache_photo(url, directory, day, thumbnail=False):
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or parsed.hostname not in IMAGE_HOSTS
                or parsed.username or parsed.password or parsed.port):
            return None
        url = urllib.parse.quote(url, safe=":/?&=%+#@,;!$()*~")
        request = urllib.request.Request(url, headers={"User-Agent": "GMFENG News/1.0"})
        limit = 20_000_000 if parsed.hostname == 'www.datocms-assets.com' else 5_000_000
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=18) as response:
            data = response.read(limit+1)
        if len(data) > limit:
            return None
        with Image.open(io.BytesIO(data)) as original:
            if original.format == 'JPEG':
                original.draft('RGB', (1600, 900))
            if min(original.size) < 120 or original.width * original.height > 24_000_000:
                return None
            picture = ImageOps.exif_transpose(original).convert("RGB")
            picture.thumbnail((480, 360) if thumbnail else (1600, 1200))
            output = io.BytesIO()
            picture.save(output, "WEBP", quality=85)
        content = output.getvalue()
        name = day + "-" + hashlib.sha256(content).hexdigest()[:16] + ".webp"
        (directory / name).write_bytes(content)
        return "/images/daily/" + name
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def prepare_edition(items, site, day):
    directory = site / "images" / "daily"
    directory.mkdir(parents=True, exist_ok=True)
    urls = []
    guardian_articles = {}
    for item in items:
        if item["title"] in HEADLINES:
            item["title_zh"] = HEADLINES[item["title"]]
        for key in ("title_zh", "summary_zh"):
            if item.get(key):
                value = re.sub(r"Jensen\\s+Huang|黃仁勳|詹森\\s*黄先生", "黄仁勋", item[key], flags=re.I)
                item[key] = re.sub(r"NVIDIA|恩维迪亚|輝達|英偉達", "英伟达", value, flags=re.I)
        url = item.get("image")
        if url and re.search(r"/cb-plus-banner|^https?://counter\.|/(?:count|pixel|tracking)\.gif(?:[?#]|$)", url, re.I):
            item["image"] = url = ""
        if url and url.startswith("https://i.guim.co.uk/") and len(guardian_articles) < 8:
            guardian_articles[url] = item["url"]
        if url and url not in urls and len(urls) < 50 and url.startswith("https://"):
            urls.append(url)
    urls = list(dict.fromkeys([*urls, *guardian_articles]))

    def cache_candidate(url):
        if url in guardian_articles:
            large = guardian_photo(guardian_articles[url], url)
            if large:
                photo = cache_photo(large, directory, day)
                if photo:
                    return photo
        return cache_photo(url, directory, day, thumbnail=False)

    with ThreadPoolExecutor(max_workers=4) as pool:
        cached = dict(zip(urls, pool.map(cache_candidate, urls)))
    for item in items:
        if cached.get(item.get("image")):
            item["image_original"] = item["image"]
            item["image"] = cached[item["image"]]
    missing = [item for item in items if not (item.get("image") or "").startswith("/images/")][:50]
    with ThreadPoolExecutor(max_workers=4) as pool:
        photos = pool.map(lambda row: article_thumbnail(row.get("url", ""), directory, day), missing)
        for item, photo in zip(missing, photos):
            if photo:
                item["image"] = photo
    keep = {Path(item["image"]).name for item in items if (item.get("image") or "").startswith("/images/daily/")}
    for photo in sorted(directory.glob("*.webp"), reverse=True)[64:]:
        if photo.name not in keep:
            photo.unlink()
    print("Cached edition photos:", sum((row.get("image") or "").startswith("/images/daily/") for row in items))

"""Polish known names and keep a bounded set of first-party lead image copies."""
import hashlib
import gzip
import json
import io
import re
import urllib.request
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit, urljoin

from PIL import Image, ImageOps

IMAGE_HOSTS = set(json.loads(Path(__file__).with_name("image-hosts.js").read_text().removeprefix("export default ")))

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


ARTICLE_HOSTS.update({
    "www.middleeasteye.net","hongkongfp.com","www.dw.com","www.cnbc.com",
    "www.cna.com.tw","www.al-monitor.com","www.npr.org","buenosairesherald.com",
    "mexiconewsdaily.com","www.dawn.com","www.chinanews.com.cn","www.inmediahk.net",
    "www.rapporteur.com","www.ft.com","www.lemonde.fr","www.yna.co.kr"
})
ARTICLE_HOSTS.update(['fortune.com', 'www.carbonbrief.org', 'hongkongfp.com', 'www.washingtonpost.com', 'www.plenglish.com', 'www.news.gov.hk', 'www.billboard.com', 'deadline.com', 'globalnews.ca'])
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

ARTICLE_HOSTS.update({'agenciabrasil.ebc.com.br','mindanews.com','dohanews.co','www.bloomberg.com','www.newmandala.org','africasacountry.com','www.crisisgroup.org'})

ARTICLE_HOSTS.update({'www.bangkokpost.com','scroll.in','dailynews.co.tz'})

ARTICLE_HOSTS.update({'havanatimes.org','www.axios.com','diariodecuba.com','www.14ymedio.com','thehill.com','www.capitalfm.co.ke'})

ARTICLE_HOSTS.update(['cambojanews.com', 'civil.ge', 'ictnews.org', 'islandsbusiness.com', 'nairametrics.com', 'news.pts.org.tw', 'oilprice.com', 'punchng.com', 'techcabal.com', 'thewitnesshk.com', 'www.bulatlat.com', 'www.desmog.com', 'www.icelandreview.com', 'www.inside.com.tw', 'www.kyivpost.com', 'www.myjoyonline.com', 'www.pravda.com.ua', 'www.rappler.com'])

ARTICLE_HOSTS.update({"www.freemalaysiatoday.com","www.philstar.com","thecradle.co","www.irrawaddy.com","www.middleeastmonitor.com","elpais.com"})

def permitted_image(parsed):
    return parsed.hostname in IMAGE_HOSTS or (
        parsed.hostname == "storage.googleapis.com" and parsed.path.startswith("/fmt-media-ecb9/v3/")
        and ".." not in parsed.path and "%" not in parsed.path and "\\" not in parsed.path)

ARTICLE_HOSTS.update({'es.euronews.com','www.dw.com','www.nzherald.co.nz','www.eldiario.es','www.chinanews.com.cn'})
def article_thumbnail(article, directory, day):
    """Try share metadata, then article photos and video posters from known publishers, without redirects."""
    try:
        page = urlsplit(article)
        if page.scheme != "https" or page.netloc not in ARTICLE_HOSTS:
            return None
        request = urllib.request.Request(urllib.parse.quote(article, safe=":/?&=%+#@,;!$()*~"), headers={"User-Agent": "GMFENG News/1.0"})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=12) as response:
            parser = SharePhoto()
            raw = response.read(1_500_000)
            if raw.startswith(b"\x1f\x8b"):
                raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read(1_500_000)
            html = raw.decode("utf-8", errors="replace")
            parser.feed(html)
            if page.netloc == 'www.cbsnews.com':
                parser.posters.extend(re.findall(r'https://assets[0-9]+[.]cbsnewsstatic[.]com/[^"<> ]+?[.]jpg',html))
        seen = set()
        for src in [parser.url, *parser.photos, *parser.posters]:
            if not src:
                continue
            try:
                url = urljoin(article, re.sub("^http:", "https:", src.strip(), flags=re.I))
                if url in seen or not permitted_image(urlsplit(url)):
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
    "Iraq's Kataeb Hezbollah claims it targeted U.S. base in Kuwait": '伊拉克真主旅称袭击了美军驻科威特基地',
    'Kyiv, Moscow trade blame over ceasefire violations': '基辅与莫斯科相互指责对方违反停火协议',
    'Holness urges Jamaicans to embrace kindness and Christmas spirit amid Melissa recovery': '牙买加总理霍尔尼斯呼吁民众在飓风“梅丽莎”灾后重建中互助互爱',
    "Uzbekistan's president honours world chess champion Sindarov and sets €430bn GDP target in annual address": '乌兹别克斯坦总统表彰国际象棋世界冠军辛达罗夫，提出4300亿欧元GDP目标',
    'Russia and Ukraine ceasefire ends with accusations of breaches but no major strikes': '俄乌停火结束，双方互指对方违约，未发生大规模袭击',
    "Sudan's military and rival RSF battle near Ethiopian border": '苏丹军方与快速支援部队在埃塞俄比亚边境附近交战',
    'Milei predicts ‘inevitable end’ to inflation in Argentina': '米莱预计阿根廷通胀终将结束',
    'The Christmas ceasefire enters its second day. Russia and Ukraine accuse each other of minor violations, but there have been no large-scale strikes.': '圣诞停火进入第二天，俄乌互指对方轻微违约，未发生大规模袭击',
    'Russia, Ukraine swap accusations over Christmas ceasefire': '俄乌互指对方违反圣诞停火协议',
    'Israeli PM warns against violence, racism ahead of Netanyahu-backed protests': '以色列总理在内塔尼亚胡支持的抗议活动前警告勿诉诸暴力和种族主义',
    'China’s Central Bank Flags Bond-Market Risks After Yields Slide': '债券收益率下滑后，中国央行提示债市风险',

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
        request = urllib.request.Request(urllib.parse.quote(article, safe=":/?&=%+#@,;!$()*~"), headers={"User-Agent": "GMFENG News/1.0"})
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
    result = download_photo(url, directory, day, thumbnail)
    if result:
        return result
    parsed = urlsplit(url)
    if parsed.hostname == "th-thumbnailer.cdn-si-edu.com" and "/https://tf-cmsv2-smithsonianmag-media.s3.amazonaws.com/" in url:
        return download_photo(url[url.index("https://tf-cmsv2"):],directory,day,thumbnail)
    if parsed.hostname == "www.washingtonpost.com" and parsed.path == "/wp-apps/imrs.php":
        src = urllib.parse.parse_qs(parsed.query).get("src",[""])[0]
        if src.startswith("https://arc-anglerfish-washpost-prod-washpost.s3.amazonaws.com/"):
            return download_photo(src,directory,day,thumbnail)

def download_photo(url, directory, day, thumbnail=False):
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not permitted_image(parsed)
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


def correct_names(original, value):
    original=original or ""
    if re.search(r'\bCoronation\b',original) and re.search(r'Nigeria|GDP|securities|research',original,re.I):
        value=re.sub(r'加冕礼|加冕典礼|加冕后(?=预计)','Coronation',value)
    if re.search(r'\bRMAF\b',original) and re.search('Malay|royal flight',original,re.I):
        value=re.sub(r'(?<!马来西亚)(?<!马来西亚皇家)皇家空军|RMAF','马来西亚皇家空军',value)
    if original.startswith('Palace:') and re.search(r'\bDDS\b|Marcos|Duterte',original):
        value=re.sub(r'^(?:宫|王宫|宫殿|总统府)[:：]','菲律宾总统府：',value)
    if 'Jeffrey Siow' in original:
        value=re.sub(r'萧杰弗里(?:\s*\(Jeffrey Siow\))?', 'Jeffrey Siow',value)
    if 'SUNA' in original and 'Sudan' in original:
        value=re.sub(r'国家通讯社\s*SUNA','苏丹通讯社（SUNA）',value)
    if 'Bloom Energy' in original:
        value=re.sub(r'布鲁姆能源|绽放能源|盛开能源','Bloom Energy',value)
    if re.search(r'\bRSF\b',original) and re.search(r'Sudan|Darfur|Khartoum',original,re.I) and not re.search(r'MSF|Doctors Without Borders|Reporters Without Borders',original,re.I):
        value=re.sub(r'无国界(?:医生|记者)(?:组织)?|\bRSF\b','快速支援部队',value)
    for source,wrong,right in [
        (r'\bReuters\b',r'Reuters|路透(?!社)','路透社'),
        (r'\bAssociated Press\b',r'Associated Press|联合新闻社','美联社'),
        (r'\bAl Jazeera\b',r'Al Jazeera|半岛电视台媒体网络','半岛电视台'),
        (r'Kata[e’\x27i]+b Hezbollah',r'卡塔布真主党|卡泰布真主党|Kataeb Hezbollah','真主旅'),
        (r'Jensen\s+Huang',r'詹森\s*黄先生|Jensen\s+Huang','黄仁勋')]:
        if re.search(source,original,re.I):
            value=re.sub(wrong,right,value,flags=re.I)
    return re.sub(r'快速支援部队[（(]快速支援部队[）)]','快速支援部队（RSF）',value)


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
                value = re.sub(r"Jensen\s+Huang|黃仁勳|詹森\s*黄先生", "黄仁勋", correct_names(item.get(key[:-3],""), item[key]), flags=re.I)
                item[key] = re.sub(r"NVIDIA|恩维迪亚|輝達|英偉達", "英伟达", value, flags=re.I)
        url = item.get("image")
        if url and re.search(r"/cb-plus-banner|/ebc[.]png[?]|^https?://counter\.|/(?:count|pixel|tracking)\.gif(?:[?#]|$)", url, re.I):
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
    for row in items:
        path = row.get("image") or ""
        if path.startswith("/images/daily/"):
            try:
                with Image.open(directory / Path(path).name) as check:
                    check.load()
                continue
            except (OSError, ValueError):
                row["image"] = row.get("image_original") or ""
        print("Photo not cached:", row["source"], (row.get("image") or "").split("/")[2:3])
    keep = {Path(item["image"]).name for item in items if (item.get("image") or "").startswith("/images/daily/")}
    for photo in sorted(directory.glob("*.webp"), reverse=True)[64:]:
        if photo.name not in keep:
            photo.unlink()
    print("Cached edition photos:", sum((row.get("image") or "").startswith("/images/daily/") for row in items))

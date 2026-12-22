"""Translate public RSS titles and snippets; reuse cached translations."""
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import urlopen
import os
import re
from news_quality import polish_zh_title

MAX_TEXT_CHARS = 900
MAX_RUN_CHARS = max(0, int(os.getenv('TRANSLATION_MAX_CHARS', '18000')))
CJK = re.compile(r'[\u3400-\u9fff]')


def _load_translator():
    import argostranslate.package as package
    import ctranslate2

    def find(packages):
        return next((p for p in packages if p.from_code=='en' and p.to_code=='zh'),None)

    model=find(package.get_installed_packages())
    if not model:
        package.update_package_index()
        package.install_from_path(find(package.get_available_packages()).download())
        model=find(package.get_installed_packages())
    if not model:
        raise RuntimeError('English-to-Chinese model unavailable')
    engine=ctranslate2.Translator(str(model.package_path / 'model'),device='cpu',compute_type='int8')
    tokenizer=model.tokenizer

    class BriefTranslator:
        def translate(self,text):
            # Short headlines and excerpts do not require a separate neural sentence splitter.
            chunks=[tokenizer.encode(t) for t in re.split(r'(?<=[.!?])\s+(?=[A-Z])',text) if t.strip()]
            results=engine.translate_batch(chunks,beam_size=3,max_decoding_length=512)
            return ''.join(tokenizer.decode(r.hypotheses[0]) for r in results)
    return BriefTranslator()


def offline_items(items, previous=None):
    """Translate selected items in place. Returns (count, errors, characters).

    Previously translated records are reused when URL and source text match.
    If the offline model cannot be installed, originals remain intact.
    """
    old_items = (previous or {}).get('items', [])
    cache = {
        (old.get('url'), old.get('title'), old.get('summary')): old
        for old in old_items if isinstance(old, dict)
    }
    errors, count, used = [], 0, 0
    translator = None
    model_failed = False

    for item in items:
        title = str(item.get('title') or '').strip()
        summary = str(item.get('summary') or '').strip()
        old = cache.get((item.get('url'), title, summary), {})
        if old.get('title_zh') and (old.get('summary_zh') or not summary):
            item['title_zh'] = polish_zh_title(old['title_zh'])
            item['summary_zh'] = old.get('summary_zh', '')
            count += 1
            continue
        if not title:
            continue
        if CJK.search(title) and (not summary or CJK.search(summary)):
            item['title_zh'] = polish_zh_title(title)
            item['summary_zh'] = summary
            count += 1
            continue
        if model_failed:
            continue
        title_part = title[:MAX_TEXT_CHARS]
        summary_part = summary[:MAX_TEXT_CHARS]
        chars = len(title_part) + len(summary_part)
        if used + chars > MAX_RUN_CHARS:
            errors.append('Offline translation character budget reached; remaining articles keep originals')
            break
        try:
            if translator is None:
                translator = _load_translator()
            zh_title = translator.translate(title_part).strip()
            zh_summary = translator.translate(summary_part).strip() if summary_part else ''
            if not zh_title or not CJK.search(zh_title):
                raise ValueError('Translation produced no Chinese title')
            item['title_zh'] = polish_zh_title(zh_title)
            item['summary_zh'] = zh_summary
            count += 1
            used += chars
        except Exception as exc:
            errors.append(f'Offline translation error: {type(exc).__name__}: {str(exc)[:120]}')
            if translator is None:
                model_failed = True
            if translator is None or len(errors) >= 15:
                errors.append('Too many translation errors; remaining articles keep originals')
                break
    return count, errors, used

def chinese(text):
    return bool(CJK.search(text or ''))

def translate_public(text):
    if not text or chinese(text) and len(CJK.findall(text)) >= len(text)*.25:
        return text
    query = urlencode(dict(client='gtx', sl='auto', tl='zh-CN', dt='t', q=text[:900]))
    with urlopen('https://translate.googleapis.com/translate_a/single?' + query, timeout=9) as r:
        return ''.join(x[0] for x in json.load(r)[0] if x and x[0]).strip()

def ready(x):
    return chinese(x.get('title_zh')) and (not x.get('summary') or chinese(x.get('summary_zh')))

def translate_items(items, previous=None):
    old = {(x['url'],x['title'],x.get('summary')):x for x in (previous or {}).get('items',[]) if ready(x)}
    def convert(x):
        cached = old.get((x['url'],x['title'],x.get('summary')))
        if cached:
            x.update(title_zh=cached['title_zh'],summary_zh=cached.get('summary_zh',''))
            return 0
        title=x['title'].strip()
        summary=(x.get('summary') or '').strip().removeprefix(title).strip()
        try:
            t=translate_public(title)
            if chinese(t):
                x['title_zh']=t
                x['summary_zh']=translate_public(summary) if summary else t
        except Exception as exc:
            print('Translation retry:',type(exc).__name__)
        return len(title)+len(summary)
    with ThreadPoolExecutor(4) as pool:
        used=sum(pool.map(convert,items))
    failed=[x for x in items if not ready(x)]
    errors=[]
    if failed:
        _,errors,extra=offline_items(failed)
        used+=extra
    return sum(map(ready,items)),errors,used

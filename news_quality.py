"""GMFENG NEWS transparent editorial heuristics; no paid AI or external calls.
Scores represent editorial prioritization, NOT truthfulness or reliability ratings.
"""
import re
import math
import difflib
import unicodedata
from collections import Counter
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit

REGIONS = ('中国','亚洲','欧洲','美洲','中东非洲','大洋洲')
# Title-based event location first. Sources provide a fallback only.
PLACES = {
 '中国': r'(?<![a-z])(?:china|chinese|hong kong|taiwan|macau|beijing|shanghai|shenzhen)(?![a-z])|中国|香港|台湾|澳门|北京|上海|深圳|广州',
 '亚洲': r'(?<![a-z])(?:japan|japanese|south korea|north korea|korean|india|indian|singapore|thailand|thai|vietnam|indonesia|malaysia|philippines|pakistan|bangladesh|myanmar|nepal|asia|asean)(?![a-z])|日本|韩国|朝鲜|印度|新加坡|泰国|越南|印尼|马来西亚|菲律宾|巴基斯坦|孟加拉|缅甸|亚洲|东盟',
 '欧洲': r'(?<![a-z])(?:europe|european union|eu leaders|britain|british|uk|england|france|french|germany|german|italy|italian|spain|spanish|ukraine|ukrainian|russia|russian|poland|turkey|turkish)(?![a-z])|欧洲|欧盟|英国|法国|德国|意大利|西班牙|乌克兰|俄罗斯|波兰|土耳其',
 '美洲': r'(?<![a-z])(?:united states|u\.s\.|usa|american|america|white house|washington|canada|canadian|mexico|mexican|brazil|brazilian|argentina|argentine|latin america|colombia|chile|peru|cuba|cuban|havana|caribbean|haiti|jamaica|venezuela|ecuador|bolivia|uruguay|paraguay|panama|costa rica|la habana)(?![a-z])|美国|白宫|加拿大|墨西哥|巴西|阿根廷|拉美|哥伦比亚|智利|秘鲁|古巴|哈瓦那|加勒比|海地|牙买加|委内瑞拉|巴拿马',
 '中东非洲': r'(?<![a-z])(?:middle east|africa|african|israel|israeli|gaza|palestin|iran|iranian|saudi|syria|syrian|lebanon|iraq|yemen|egypt|egyptian|nigeria|kenya|south africa|sudan)(?![a-z])|中东|非洲|以色列|加沙|巴勒斯坦|伊朗|沙特|叙利亚|黎巴嫩|伊拉克|也门|埃及|尼日利亚|肯尼亚|南非|苏丹',
 '大洋洲': r'(?<![a-z])(?:australia|australian|new zealand|zealand|oceania|fiji|papua new guinea)(?![a-z])|澳大利亚|新西兰|大洋洲|斐济|巴布亚新几内亚',
}
COMPILED = {k: re.compile(v,re.I) for k,v in PLACES.items()}
TOPIC_PATTERNS = [
 ('政治',r'(?<![a-z])(?:election|vote|parliament|president|prime minister|minister|government|policy|congress|senate|protest|diplomacy|summit)(?![a-z])|选举|议会|总统|总理|政府|外交|政策|抗议|峰会'),
 ('商业',r'(?<![a-z])(?:economy|economic|inflation|interest rate|central bank|stocks|markets|trade|tariff|business|profit|earnings|gdp)(?![a-z])|经济|通胀|央行|利率|贸易|关税|股市|利润|财报|市场'),
 ('科技',r'(?<![a-z])(?:artificial intelligence|ai|semiconductor|chipmaker|chips|robot|cybersecurity|technology|software)(?![a-z])|人工智能|芯片|半导体|机器人|网络安全|科技'),
 ('科学',r'(?<![a-z])(?:research|scientists|science|spacecraft|climate|environment|vaccine)(?![a-z])|科学|研究|航天|气候|环境|疫苗'),
 ('安全',r'(?<![a-z])(?:war|ceasefire|airstrike|attack|invasion|conflict|military|earthquake|flood|typhoon|hurricane)(?![a-z])|战争|停火|空袭|袭击|冲突|地震|洪水|台风|飓风'),
]
TOPIC_COMPILED = [(k,re.compile(v,re.I)) for k,v in TOPIC_PATTERNS]
STOP = {'the','a','an','of','to','in','on','for','and','or','at','as','by','with','from','after','over','amid','into','is','are','was','were','will','could','would','may','new','latest','live','update','breaking','says','say','said','about','how','why','what','who','this','that','its','their','his','her','first','more','than','under','up','down','world','news','global','today'}

def normalize_url(url):
 try:
  p=urlsplit(url or '')
  if p.scheme not in ('https','http'):return ''
  qs=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid','mc_cid','mc_eid')]
  return urlunsplit((p.scheme.lower(),p.netloc.lower().removeprefix('www.'),p.path.rstrip('/') or '/',urlencode(qs),''))
 except ValueError:return ''

def tokens(title):
 s=unicodedata.normalize('NFKC',str(title or '')).lower()
 s=re.sub(r'\b(?:breaking|live updates?|exclusive|latest)\b',' ',s)
 return {w for w in re.findall(r'[a-z][a-z0-9]{2,}|\d+(?:\.\d+)?|[\u4e00-\u9fff]{2,}',s) if w not in STOP}

def region_for(item):
 title=str(item.get('title') or '')
 hits={r:len(p.findall(title)) for r,p in COMPILED.items()}
 if any(hits.values()):
  region=max(REGIONS,key=lambda r:hits[r])
  return region,'标题地点关键词（启发式）'
 category=str(item.get('category') or '')
 if category in REGIONS:return category,'来源栏目推断（低置信度）'
 return '其他','地区未确定'

from editorial_checks import music, phase

def topic_for(item):
 if music(item['title']):return '娱乐'
 if phase(item['title'])=='strike':return '政治' 
 if item.get('category') == '娱乐' or re.search(r'\b(?:box office|film festival|grammys?|oscars?|cinema|concert tour|music awards|film premiere)\b|票房|電影節|电影节|演唱會|演唱会|金馬獎|金马奖|金曲獎|金曲奖', str(item.get('title') or ''), re.I):
  return '娱乐'
 text=str(item.get('title') or '')+' '+str(item.get('summary') or '')[:180]
 hits=[(topic,len(pattern.findall(text))) for topic,pattern in TOPIC_COMPILED]
 if max((n for _,n in hits),default=0):return max(hits,key=lambda x:x[1])[0]
 category=str(item.get('category') or '')
 if category=='商业经济':return '商业'
 if category=='科技AI':return '科技'
 if category=='科学环境':return '科学'
 return '综合'

def major_obituary(title):
 """Recognize direct death reports about prominent public or business figures."""
 return bool(
  re.search(r"\b(?:dies|died|dead|passes away|passed away)\b|去世|逝世|辞世", title, re.I)
  and not re.search(r"\b(?:CBS|company|group|university|vice|board|TDB|club|association) president\b",title,re.I)
  and re.search(r"\b(?:Warren Buffett|Berkshire Hathaway|president|prime minister|pope|Nobel|legendary investor|chairman|founder)\b|巴菲特|总统|总理|教皇|诺贝尔|创始人|董事长", title, re.I)
  and not re.search(r"\b(?:rumou?r|hoax|false|if|anniversary|years? ago)\b|谣言|假消息|网传|若|周年|辟谣|去世后", title, re.I)
 )

def editorial_score(item,now=None):
 """Conservative 0-10 editorial priority score, with explainable reasons."""
 title=str(item.get('title') or '')
 summary=str(item.get('summary') or '')
 content=(title+' '+summary[:300]).lower()
 score=5.0;reasons=[]
 major=[(r'(?<![a-z])(?:ceasefire|invasion|earthquake|hurricane|emergency|election results|central bank|interest rate decision|gdp|major breakthrough)(?![a-z])|停火|地震|飓风|紧急状态|选举结果|央行|利率决议|重大突破',1.6,'重大公共事件'),
 (r'(?<![a-z])(?:election|parliament|president|prime minister|government|summit|war|conflict|tariff|inflation|ai|semiconductor)(?![a-z])|选举|议会|总统|总理|政府|战争|冲突|关税|通胀|人工智能|芯片',0.9,'公共政策或产业影响'),
 (r'(?<![a-z])(?:climate|flood|public health|science|research|energy|trade)(?![a-z])|气候|洪水|公共卫生|科学|研究|能源|贸易',0.5,'公共利益相关')]
 for pat,weight,reason in major:
  if re.search(pat,content,re.I):score+=weight;reasons.append(reason)
 if (re.search(r'\b(?:CEO|chief executive)\b|首席执行官|执行长|執行長', title, re.I)
     and re.search(r'resign|steps? down|ousted|interim|辞任|辞职|辭任|卸任|接任', title, re.I)
     and not re.search(r'could|might|if |rumou?r|传闻|傳聞|若|可能', title, re.I)):
  score+=2.3;reasons.append('公司管理层重大变动')
 if major_obituary(title):
  score=max(score,8.5);reasons.append('重要公共或商业人物逝世报道')
 if re.search(r'export controls?|chip curbs|bond.market risks|出口管制|增量政策|芯片限制|央行降息',title,re.I):
  score+=1.8;reasons.append('产业监管或宏观政策变化')
 if re.search(r'holiday spirit|christmas spirit|holiday greetings|christmas message|节日问候',title,re.I):
  score-=1.6;reasons.append('节日特写')
 if re.search(r'central bank (?:chief|governor).*?(?:step|resign)|央行行长.*辞职',title,re.I):
  score+=1.2;reasons.append('央行领导层变动')
 if re.search(r'air ?strikes?|military strikes?|bombardment|空袭|空襲|军事打击|军事袭击|轰炸|斷交|断交|(?:breaks?|severs?|cuts?) diplomatic (?:relations|ties)|bombardeos?|rompe relaciones diplomáticas',title,re.I):
  score+=2.6;reasons.append('军事行动或外交关系重大变化')
 if re.search(r'state of emergency|mass evacuation|mandatory evacuation|ceasefire (?:deal reached|takes effect)|declares? (?:a )?pandemic|紧急状态|强制疏散|大规模撤离|停火协议生效|宣布全球大流行',title,re.I):
  score+=1.8;reasons.append('重大应急措施或停火进展')
 if len(title)<14:score-=0.3
 if not summary:score-=0.3
 if re.search(r'(?i)\b(?:opinion|editorial|review|horoscope|celebrity gossip|live blog)\b|星座|娱乐八卦|评论文章',title):score-=1.1;reasons.append('观点或轻资讯降权')
 # Avoid equating a publisher, geography, or repeated keywords with importance.
 if music(title):
  score=min(score,6.2);reasons=['文娱人物讣闻']
 elif phase(title)=='strike':
  score=max(score,9.3);reasons.append('已报道军事行动')
 elif phase(title)=='preview':
  score=min(score,7.8);reasons.append('行动尚未确定')
 score=max(0,min(9.5,round(score,1)))
 return score,('；'.join(reasons) if reasons else '常规新闻')+'；规则优先级估计，非事实可信度评级'

def duplicate_reason(a,b):
 """Return reason only for high-confidence same-event pairs; prefer false negatives to false merges."""
 u,v=normalize_url(a.get('url')),normalize_url(b.get('url'))
 if u and u==v:return 'same_url'
 ta,tb=str(a.get('title') or ''),str(b.get('title') or '')
 if not ta or not tb:return None
 if (major_obituary(ta) and major_obituary(tb)
     and re.search(r'Warren Buffett|巴菲特',ta,re.I)
     and re.search(r'Warren Buffett|巴菲特',tb,re.I)):
  return 'same_buffett_obituary'

 na=re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',ta).lower())
 nb=re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',tb).lower())
 if na==nb:return 'same_title'
 A,B=tokens(ta),tokens(tb)
 if not A or not B:return None
 shared=A&B
 if len(shared)<3:return None
 jac=len(shared)/len(A|B)
 cover=len(shared)/min(len(A),len(B))
 if jac>=0.74 and cover>=0.82:return 'same_event_tokens'
 if jac>=0.54 and cover>=0.78 and difflib.SequenceMatcher(None,na,nb).ratio()>=0.73:return 'same_event_similarity'
 return None

def deduplicate(items):
 # Only compare pairs that can satisfy at least one duplicate rule.
 from collections import defaultdict
 index=defaultdict(list)
 kept=[];stats=Counter()
 for item in items:
  title=str(item.get('title') or '')
  keys=[('url',normalize_url(item.get('url'))),
        ('title',re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',title).lower()))]
  if major_obituary(title): keys.append(('special','obituary'))
  candidates={n for key in keys for n in index[key]}
  words=tokens(title)
  overlap=Counter(n for word in words for n in index[('word',word)])
  candidates.update(n for n,count in overlap.items() if count>=3)
  reason=next((r for n in sorted(candidates) if (r:=duplicate_reason(item,kept[n]))),None)
  if reason:stats[reason]+=1
  else:
   for key in keys:index[key].append(len(kept))
   for word in words:index[('word',word)].append(len(kept))
   kept.append(item)
 return kept,dict(stats)

# Exact substitutions only; avoid generative rewrites that might alter facts.
ZH_TITLE_TERMS = [
 (r'训斥辩论','不信任辩论'),
 (r'不信任投票辩论','不信任案辩论'),
 (r'人工智能智能','人工智能'),
 (r'美利坚合众国总统','美国总统'),
 (r'联合国组织','联合国'),
]
def polish_zh_title(title):
 s=re.sub(r'\s+',' ',str(title or '')).strip()
 for old,new in ZH_TITLE_TERMS:s=re.sub(old,new,s)
 s=re.sub(r'\s+([，。！？：；])',r'\1',s)
 s=re.sub(r'([，。！？：；])\1+',r'\1',s)
 return s

# Compare the full candidate pool, not just the 50 front-page slots.
ANGLE_KEYS = [
 (r'chip(?:s)?|semiconductor|芯片|晶片|半导体',r'curbs?|export controls?|restrictions?|出口管制|出口限制|芯片限制'),
 (r'\bcuba[n]?s?\b|havana|古巴|哈瓦那',r'air ?strikes?|attack|bombard|military|diplomatic ties|空袭|空襲|军事打击|断交|袭击'),
 (r'ukrain|kyiv|乌克兰|烏克蘭',r'missile|strike|air raid|导弹|空袭|袭击'),
 (r'gaza|加沙|加薩',r'death toll|killed|死亡人数|丧生'),
]
def perspective_keys(x):
 text=(x['title']+' '+(x.get('title_zh') or '')).lower()
 topics={i for i,(a,b) in enumerate(ANGLE_KEYS) if re.search(a,text) and re.search(b,text)}
 words={w for w in tokens(text) if len(w)>=4 and not w.isnumeric()}
 for chunk in re.findall(r'[一-鿿]{4,}',text):
  words.update(chunk[i:i+4] for i in range(len(chunk)-3))
 return topics,words

def attach_coverage(items,candidates):
 from datetime import datetime
 def desk(row):
  host=urlsplit(row['url']).hostname or ''
  return re.sub(r'^(www|en|english|news)\.', '',host)
 pool=[(x,*perspective_keys(x),normalize_url(x['url']),desk(x),datetime.fromisoformat(x['published'])) for x in candidates if x['url'].startswith('https://')]
 extra={}
 for item in items:
  keys,words=perspective_keys(item)
  when=datetime.fromisoformat(item['published'])
  matches=[]
  for x,k,w,url,host,date in pool:
   if host==desk(item) or x['source']==item['source'] or abs((date-when).total_seconds())>48*3600:continue
   common=words&w
   direct=duplicate_reason(item,x)
   if direct=='same_url':continue
   if not direct and not keys&k and not (len(common)>=3 and len(common)/len(words|w)>=.32):continue
   matches.append(((bool(direct),len(common),date),x,url,host))
  seen=set();coverage=[]
  for (direct,_,_),x,url,host in sorted(matches,key=lambda m:m[0],reverse=True):
   if host in seen or url in seen or x['source'] in seen:continue
   seen.update([host,url,x['source']])
   row=extra.setdefault(url,{k:x[k] for k in ('title','url','source','published','title_zh') if k in x})
   coverage.append({'direct':direct,'report':row})
   if len(coverage)==5:break
  item['coverage']=coverage
 return [v for v in extra.values() if not v.get('title_zh')]

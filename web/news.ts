import { reviewed } from './editorial';
import reviewSignatures from './data/reviewed-signatures.json';
import localImages from './data/images.json';
export type Raw = {coverage?:{direct:boolean;report:Raw}[];id:string;title:string;title_zh?:string;summary?:string;summary_zh?:string;url:string;source:string;published:string;image?:string;region?:string;topic?:string;category?:string;[key:string]:unknown};
export type Event = {coverage?:Raw["coverage"];id:string;title:string;summary:string;original:string;published:string;firstPublished:string;image:string;imageSource?:string;regions:string[];places:string[];regionBasis:string;topic:string;kind:string;score:number;dimensions:{label:string;value:number;max:number;reason:string}[];sources:{name:string;url:string;title:string;original:string;published:string}[];reviewed:boolean;mergedBy:string};
export const REGION_ORDER=['中国','亚洲','欧洲','美洲','中东与非洲','大洋洲','跨地区'];
export const TOPICS=['国际政治','商业经济','科技与 AI','社会民生','科学环境','文化生活','娱乐'];
export function clean(s:unknown){return String(s||'').replace(/<[^>]*>/g,'').replace(/&amp;/g,'&').replace(/&#\d+;/g,'').replace(/\s+/g,' ').trim();}
export function canonical(s:string){try{const u=new URL(s);if(u.protocol!=='https:')return '';for(const k of [...u.searchParams.keys()])if(/^(utm_|at_|traffic_source|fbclid)/.test(k))u.searchParams.delete(k);u.hash='';return u.toString().replace(/\/$/,'');}catch{return '';}}
// Pinned to the reviewed source text: later updates must not inherit stale editorial copy.
function editorialFor(n:Raw){return (reviewSignatures as Record<string,string>)[n.id]===hash(clean(n.title)+'\n'+clean(n.summary))?reviewed[n.id]:undefined;}
const lower=(n:Raw)=>clean(n.title+' '+n.title_zh).toLowerCase();
const geography:{r:string;p:string;re:RegExp}[]=[
{r:'中国',p:'香港',re:/hong kong|香港|legco/i},{r:'中国',p:'台湾',re:/taiwan|taipei|台湾|台灣|台海/i},
{r:'中国',p:'中国大陆',re:/\bchina\b|\bbeijing\b|\bshenzhen\b|中国|中國|北京|深圳|解放军/i},
{r:'亚洲',p:'日本',re:/\bjapan|tokyo|日本|东京/i},{r:'亚洲',p:'韩国',re:/south korea|韩国|韓國/i},{r:'亚洲',p:'东南亚',re:/singapore|傅海燕|indonesia|malaysia|najib|simba|新加坡|印尼|马来西亚|納吉|纳吉/i},{r:'亚洲',p:'印度',re:/\bindia\b|印度/i},
{r:'欧洲',p:'欧洲',re:/\buk\b|britain|british|france|french|german|lithuania|ukraine|russia|turk|欧洲|英国|法国|立陶宛|俄罗斯|俄乌|俄军|乌克兰|土耳其/i},
{r:'美洲',p:'美国',re:/\bus\b|\bu\.s\.|united states|trump|biden|hegseth|massie|white house|american|musk|美国|特朗普|拜登|赫格塞思|马斯克/i},
{r:'美洲',p:'古巴',re:/\bcuba(?:n)?\b|havana|la habana|古巴|哈瓦那/i},
{r:'美洲',p:'拉丁美洲',re:/argentina|milei|brazil|venezuela|colombia|ecuador|mexico|caribbean|haiti|jamaica|chile|panama|委内瑞拉|墨西哥|加勒比|巴拿马|阿根廷|米莱|巴西/i},
{r:'中东与非洲',p:'中东',re:/iran|gaza|qatar|israel|egypt|abu dhabi|uae|阿布扎比|阿联酋|伊朗|加沙|卡塔尔|以色列|埃及/i},
{r:'中东与非洲',p:'非洲',re:/south africa|\banc\b|senegal|uganda|ethiopia|埃塞俄比亚|南非|非国大/i},
{r:'大洋洲',p:'澳大利亚',re:/victoria|darwin|australia|北领地|维州|维多利亚|达尔文|澳大利亚/i},{r:'大洋洲',p:'新西兰',re:/new zealand|新西兰/i}
];
export function locate(n:Raw){const t=lower(n);const hits=geography.filter(x=>x.re.test(t));if(hits.length)return {regions:[...new Set(hits.map(x=>x.r))],places:[...new Set(hits.map(x=>x.p))],basis:'依据标题中的事件地点与参与方；可同时归属多个地区'};
// A publisher's location is never evidence of an event's location.
return {regions:['跨地区'],places:['地点待确认'],basis:'标题无明确地点，保留为跨地区；未根据媒体所在地推断'};}
export function topic(n:Raw){const t=lower(n);
if(/los lobos|\b(?:singer|songwriter|guitarist|drummer|musician|rock band|rapper)\b|乐队|歌手/i.test(n.title)&&/dies|dead|died|passes away|去世|逝世/i.test(n.title))return '娱乐';
if(n.topic==='娱乐'||n.category==='娱乐'||/\b(?:box office|film festival|grammys?|oscars?|cinema|concert tour|music awards|film premiere)\b|票房|電影節|电影节|演唱會|演唱会|金馬獎|金马奖|金曲獎|金曲奖/i.test(n.title+' '+(n.title_zh||'')))return '娱乐';
if(/climate|net zero|emission|cop31|气候|排放|电动车销售/.test(t))return '科学环境';if(/booker|novel|lewis|infertility|布克|小说|刘易斯|不孕/.test(t))return '文化生活';if(/ai\b|nvidia|gpu|spy tools|cyber|科技|人工智能|英伟达|网络攻击|频谱|窃听/.test(t))return '科技与 AI';if(/buffett|berkshire|巴菲特|伯克希尔|airline|air india|austerity|econom|航空|紧缩|经济/.test(t))return '商业经济';if(/hospital|pain|flood|blast|explosion|shot|student aid|cruise|医院|疼痛|洪|爆炸|枪击|辅助会|邮轮/.test(t))return '社会民生';return '国际政治';}
export function normalizeNames(text:string) {
  return text.replace(/Jensen\s+Huang|Jen-Hsun\s+Huang|黃仁勳/gi,'黄仁勋')
    .replace(/NVIDIA|輝達|辉达|英偉達/gi,'英伟达');
}
export function polishTitle(n:Raw){let zh=clean(n.title_zh);const broken=/[,，:：]$/.test(zh)||(!/[一-龥]/.test(zh)&&zh.length<8);const sentence=clean(n.summary_zh).split(/[。！？]/)[0];if(broken&&sentence.length>=12&&sentence.length<=65)zh=sentence;else if(broken)zh=n.title;return normalizeNames(clean(zh||n.title)).replace(/黄詹森|黄延生/g,'黄仁勋').replace(/恩维迪亚/g,'英伟达').replace(/\s*([，。！？：；])\s*/g,'$1').replace(/[,，。；;]+$/,'');}
const eventRules:[string,RegExp][]=[
 ['buffett-obituary',/^(?!.*(?:rumou?r|hoax|false|anniversary|years? ago|谣言|假消息|网传|若|周年|辟谣|去世后))(?=.*(?:warren buffett|巴菲特))(?=.*(?:\bdies\b|\bdied\b|\bdead\b|passed away|去世|逝世))/i],
 ['turkey-steel-blast',/((turk|土耳其).*(steel|钢|鋼).*(blast|explosion|爆炸))|((explosion|blast).*turk)/i],
 ['gaza-floods',/(gaza|加沙).*(flood|洪水|暴雨)|(flood|洪水).*(gaza|加沙)/i],
 ['iran-war-over',/(iran|伊朗).*(effectively over|基本结束|有效结束)|(effectively over|基本结束|有效结束).*(iran|伊朗)/i],
 ['hegseth-impeach',/(hegseth|赫格塞思|赫格塞斯).*(impeach|弹劾)|(impeach|弹劾).*(hegseth|赫格塞思|赫格塞斯)/i],
 ['huang-resignation', /(?=.*(?:nvidia|英伟达|輝達))(?=.*(?:jensen huang|黄仁勋|黃仁勳))(?=.*(?:resigned|resigns|辞任|辭任))/i],
 ['huang-allegations',/(nvidia|huang|黄仁勋|黃仁勳|英伟达|輝達).*(affair|spy|scandal|allegations|风波|间谍|私情|争议|丑闻|指控|風波|間諜|外遇)|(affair|spy|scandal).*(nvidia|huang)/i]
];
function groupKey(n:Raw){
 if(/gene jankowski/i.test(n.title)&&/\bdies\b/i.test(n.title))return 'gene-jankowski-obituary';
const t=lower(n); // Keep policy effects and distinct opinion angles as separate events.
if(/commentary|opinion|分析：|评论：|may test|gpu|supplies/.test(t))return '';
// Match a specific development, not merely the conflict or countries.
const h=n.title.toLowerCase();
if(/los lobos/.test(h)&&/louie p[ée]rez/.test(h)&&/dead|dies|died/.test(h))return 'los-lobos-perez-obituary';
if(/\buk\b|britain/.test(h)&&/withdraws? (?:embassy staff|diplomats) from iran/.test(h))return 'uk-iran-embassy-withdrawal';
if(/^(?:trump says the u\.s\. has launched airstrikes against iran|iran war live: us, israel launch air strikes as blasts rock iran)$/i.test(h))return 'us-israel-iran-strikes';
if(/^(?:u\.?s\.?,? (?:and )?israel (?:launch|resume)|iran war live: us, israel launch|eeuu e israel lanzan)/.test(h)&&/strikes? (?:on|against) iran|bombardeos contra irán/.test(h)&&!/[?]|denies|may |could /.test(h))return 'us-israel-iran-strikes';
if(/cuba|havana|古巴|哈瓦那/.test(t)&&/trump|特朗普|川普|美国|美國|\bu\.?s\.?\b|estados unidos/.test(t)){
 if(/(?:sever|break|cut|end)\w* diplomatic (?:relations|ties)|断交|斷交|断绝外交|rompe relaciones diplomáticas/.test(t)&&!/could|might|可能|呼吁/.test(t))return 'cuba-us-diplomatic-break';
 if(/defends?|defending|辩护/.test(t)&&/airstrikes?|strikes|空袭/.test(t)&&/trump|特朗普/.test(t))return 'trump-cuba-strike-defense';
}

if(/trump|川普|特朗普/.test(t)&&/chip|芯片|晶片/.test(t)&&/export|controls?|curbs|chip bill|出口管制|限制/.test(t)&&/won.t sign|refuses? to sign|will not (?:sign|veto)|allow.*(?:passage|become law)|不會簽署|不会签署|不否决/.test(t))return 'us-chip-unsigned-passage';
if(/jayakumar/.test(h)&&/sabarimala/.test(h)&&/dies|died/.test(h))return 'jayakumar-death';
if(/israel/.test(h)&&/central bank/.test(h)&&/chief|governor/.test(h)&&/steps? down|resigns?/.test(h))return 'israel-central-bank-resignation';
if(/trump/.test(h)&&/federal reserve/.test(h)&&/dangerous/.test(h)&&/enemy/.test(h))return 'trump-fed-enemy';
if(/hasina/.test(h)&&/arrives? at/.test(h)&&/border/.test(h)&&/bangladesh/.test(h)&&/return/.test(h))return 'hasina-border-arrival';
if(/michael d higgin/.test(h)&&/cuba/.test(h)&&/advised against/.test(h))return 'higgins-cuba-advice';
if(/kyiv|ukrain|基辅|乌克兰|俄乌/.test(t)&&/moscow|russia|莫斯科|俄罗斯|俄乌/.test(t)&&/ceasefire|truce|停火/.test(t)&&/trade blame|trade accusations|swap accusations|accuse each other|相互指责|互指/.test(t)&&!/kills?|dead|死亡|遇难|结束|ends?\b/.test(t))return 'ru-ua-mutual-truce-claims';
if(/beijing|china|北京|中国/.test(t)&&/\bus\b|美国|美方/.test(t)&&/chip|芯片/.test(t)&&/curbs|controls|限制|管制/.test(t)&&/vows to (hit back|retaliate)|誓言反击|将反制/.test(t))return 'china-chip-countermeasure';
if(/iraq|伊拉克/.test(t)&&/kuwait|科威特/.test(t)&&/u\.?s\.? base|美军基地|美国.*基地/.test(t)&&/claims? (it )?targeted|声称袭击/.test(t))return 'iraq-kuwait-base-claim';
if(/trump|川普|特朗普/.test(h)&&/china|chinese|北京|中国|中國/.test(h)&&/chips?|晶片|芯片/.test(h)&&/sign|approve|impose|將簽|将签/.test(h)&&/bill|export control|crackdown|法案/.test(h)&&!/reject|refuse|veto|not sign|won.t sign|否决|不會簽|不会签/.test(h))return 'us-chip-export-signing';
if(/(?:us|u\.s\.).*china|china.*(?:us|u\.s\.)|中美|美中/.test(h)&&/trade truce|贸易休战|貿易休戰/.test(h)&&/extend|延至|延长/.test(h)&&!/stocks|market|股市|calls for/.test(h))return 'us-china-trade-extension';
if(/putin|普京/.test(h)&&/ceasefire|truce|停火/.test(h)&&/generally|largely holding|总体遵守/.test(h)&&/ukrain|乌克兰|俄乌/i.test(t+' '+n.summary))return 'putin-ukraine-truce-status';
return eventRules.find(([,r])=>r.test(t))?.[0]||'';}
const stop=new Set('the a an in on at of for as to is are has have and with over after says said what why how from its it will by not this that live video'.split(' '));
function tokens(s:string){return new Set(clean(s).toLowerCase().replace(/[^a-z0-9\s]/g,' ').split(/\s+/).filter(t=>t.length>2&&!stop.has(t)));}
function similar(a:Raw,b:Raw){const x=tokens(a.title),y=tokens(b.title);const overlap=[...x].filter(t=>y.has(t)); // Require uncommon entities plus near-identical action words, not shared topic alone.
return x.size>=5&&y.size>=5&&overlap.length>=5&&overlap.length/(x.size+y.size-overlap.length)>=.64;}
function hash(s:string){let x=2166136261;for(const c of s)x=Math.imul(x^c.charCodeAt(0),16777619);return (x>>>0).toString(36);}
export function buildEvents(input:Raw[]):Event[]{const groups:{key:string;rows:Raw[];method:string}[]=[];const urls=new Set<string>();for(const row of input){if(!row||!clean(row.title)||!canonical(row.url)||!Number.isFinite(Date.parse(row.published)))continue;const n={...row,title:clean(row.title),title_zh:editorialFor(row)?.[0]||row.title_zh,url:canonical(row.url)};if(urls.has(n.url))continue;urls.add(n.url);const key=groupKey(n);const found=groups.find(g=>Math.abs(Date.parse(g.rows[0].published)-Date.parse(n.published))<=(key==='us-israel-iran-strikes'?12:72)*3600000&&((key&&g.key===key)||(!key&&!g.key&&g.rows.slice(0,1).some(r=>clean(r.title).toLowerCase()===n.title.toLowerCase()||similar(r,n)))));if(found){found.rows.push(n);found.method=key?'共同实体与事件动作（72小时内）':'标题实体与动作高度相似（72小时内）';}else groups.push({key,rows:[n],method:'单篇报道'});}
return groups.map(g=>{g.rows.sort((a,b)=>Date.parse(b.published)-Date.parse(a.published));const primary=g.rows[0];const edit=editorialFor(primary);const locs=g.rows.map(locate);const regions=[...new Set(locs.flatMap(x=>x.regions))].filter(x=>x!=='跨地区');const t=g.rows.map(lower).join(' ');const cat=topic(primary);const transition = /(?:resigns?|resigned|steps down|辞任|辭任)/i.test(t) && /(?:CEO|chief executive|首席执行官|執行長)/i.test(t);const obituary=cat!=="娱乐"&&!/\b(?:CBS|company|group|university|vice|board|TDB|club|association) president\b/i.test(primary.title)&&/\b(?:dies|died|dead|passes away|passed away)\b|去世|逝世|辞世/i.test(primary.title)&&/\b(?:Warren Buffett|Berkshire Hathaway|president|prime minister|pope|Nobel|legendary investor|chairman|founder)\b|巴菲特|总统|总理|教皇|诺贝尔|创始人|董事长/i.test(primary.title)&&!/\b(?:rumou?r|hoax|false|if|anniversary|years? ago)\b|谣言|假消息|网传|若|周年|辟谣|去世后/i.test(primary.title);const monetary=g.key==='israel-central-bank-resignation';const policy=g.key==='us-chip-unsigned-passage'||g.key==='china-chip-countermeasure'||/export controls?|tariffs?|出口管制|关税/.test(t)||g.key==='us-chip-export-signing'||g.key==='us-china-trade-extension';
const crisis=/earthquake|地震|flood|洪水|暴雨|台风|typhoon/.test(t)&&/death toll|killed|dead\b|trapped|死亡|遇难|被困/.test(t);
const routine=/exchange rates?|foreign currency rates|holiday greetings|merry christmas|今日外币汇率|圣诞祝福/.test(t);
const preview=/\b(?:may|could|might|mulls?|plans?|weighs?|potential|not|denies|if|would|possible|fears?)\b|可能|考虑|否认/.test(t);
const launched=!preview&&(/\b(?:launch(?:es|ed)?|resume[sd]?|conduct(?:ed|s)?)\b.{0,28}\b(?:air ?strikes?|military strikes?|major strikes?)\b|发动.{0,10}空袭|lanzan .{0,25}bombardeos/.test(t));
const majorConflict=!preview&&/air ?strikes?|military strikes?|bombardment|空袭|空襲|军事打击|军事袭击|轰炸|断交|斷交|severs? diplomatic|breaks? diplomatic/.test(t)||['iraq-kuwait-base-claim','ru-ua-mutual-truce-claims'].includes(g.key);
const urgent=/state of emergency|mass evacuation|mandatory evacuation|ceasefire (?:deal reached|takes effect)|declares? (?:a )?pandemic|紧急状态|强制疏散|大规模撤离|停火协议生效|宣布全球大流行/.test(t);
const publicImpact=launched?4:urgent?4:monetary?3.5:majorConflict?3.9:routine?1.2:crisis?4:policy?3.7:obituary?3.8:transition?3.7:/\b(?:war|military|invasion|ceasefire)\b|战争|会谈|talks|爆炸|blast|explosion|flood|洪水|暴雨|impeach|弹劾|election|选举/.test(t)?3.7:/policy|政府|议员|hospital|医院|climate|气候|funding|拨款/.test(t)?3.1:2.3;const breadth=launched?3:urgent?2.7:monetary?2.1:majorConflict?2.6:routine?1.1:crisis?2.3:policy?2.7:obituary?2.6:regions.length>1?2.6:/national|全国|总统|president|\bwar\b|战争|climate|气候|nvidia|英伟达/.test(t)?2.1:1.4;const lasting=launched?2:urgent?1.9:monetary?1.8:majorConflict?1.8:routine?0.6:policy||crisis?1.9:obituary?1.8:transition?1.9:/\b(?:war|military|invasion|ceasefire)\b|战争|会谈|talks|policy|政策|climate|气候|election|选举|hospital|医院|education|教育|\bai\b|人工智能|议案|频谱/.test(t)?1.8:1.1;const media=new Set(g.rows.map(n=>/^(?:法国 · Le Monde|Le Monde English)/.test(n.source)?'Le Monde':/^(?:DW |德国之声)/.test(n.source)?'DW':/^(?:France24|法国24台)/.test(n.source)?'France24':n.source.startsWith('BBC')?'BBC':n.source.startsWith('Guardian')?'Guardian':n.source.startsWith('SCMP')?'SCMP':n.source.startsWith('CNA')?'CNA':n.source.startsWith('ABC')?'ABC':n.source.replace(/ (English|All)$/, ''))).size;const cross=media>=4?1:media>=2?.7:.2;const dimensions=[{label:'公共影响',value:publicImpact,max:4,reason:launched?'报道显示军事行动已经展开':urgent?'重大应急措施或停火进展':crisis?'灾害已涉及人员伤亡或被困':policy?'跨境贸易与出口管制政策':routine?'例行信息或节日问候':'生命安全、公共政策及公共服务的影响程度'},{label:'影响范围',value:breadth,max:3,reason:crisis?'灾害影响当地居民及救援人员':'标题涉及的地区与受影响群体；不按媒体所在地判断'},{label:'持续影响',value:lasting,max:2,reason:'政策、冲突、气候与技术等长期影响线索'},{label:'报道广度',value:cross,max:1,reason:`${media} 家媒体的报道；不代表独立证实`}];
const photos = g.rows.map(row => ({
  url: (localImages as Record<string,string>)[row.id] || row.image,
  source: row.source
}));
const photo = photos.find(candidate => candidate.url?.startsWith('/images/')) || photos.find(candidate => candidate.url);
const title=edit?.[0]||polishTitle(primary);const summary=edit?.[1]||clean(primary.summary_zh||primary.summary);
return {coverage:g.rows.flatMap(row=>row.coverage||[]),id:hash((g.key||canonical(primary.url))+'|'+(g.key?g.rows.at(-1)!.published.slice(0,10):'')),title,summary,original:primary.title,published:primary.published,firstPublished:g.rows.at(-1)!.published,image:photo?.url||'',imageSource:photo?.source,regions:regions.length?regions:['跨地区'],places:[...new Set(locs.flatMap(x=>x.places))],regionBasis:locs[0].basis,topic:cat,kind:/commentary|opinion|评论|观点/.test(t)?'观点':/analysis|explains|解读|分析/.test(t)?'解读':'报道',score:Math.round(dimensions.reduce((a,x)=>a+x.value,0)*10)/10,dimensions,sources:g.rows.map(n=>({name:n.source,url:n.url,title:editorialFor(n)?.[0]||clean(n.title_zh||n.title),original:n.title,published:n.published})),reviewed:!!edit,mergedBy:g.method};}).sort((a,b)=>b.score-a.score||Date.parse(b.published)-Date.parse(a.published));}

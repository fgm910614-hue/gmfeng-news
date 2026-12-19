import {useState,useEffect,createContext,useContext} from 'react'
import {feeds} from '../feeds.json'
import type {Event} from './news'

const lenses=new Map(feeds.map(s=>[s.name,s.lens]))
const Marks=createContext<Record<string,string>>({})
export function MarkProvider({children}:{children:React.ReactNode}){
  const [marks,set]=useState({})
  useEffect(()=>{fetch('/data/marks.json').then(r=>r.ok?r.json():{}).then(set).catch(()=>{})},[])
  return <Marks.Provider value={marks}>{children}</Marks.Provider>
}
function host(url:string){try{return new URL(url).hostname}catch{return ''}}
export function Mark({source}:{source:{url:string,name:string}}){
  const src=useContext(Marks)[host(source.url)]
  return <span aria-hidden="true" className="press-mark">{src?<img src={src} alt=""/>:source.name.slice(0,1)}</span>
}
export function Directory({events}:{events:Event[]}){
  const [all,toggle]=useState(false),[query,search]=useState(''),[page,go]=useState(0),[category,choose]=useState('')
  const used=new Map<string,typeof feeds[number]>()
  for(const e of events) for(const s of e.sources) if(!used.has(s.name)) used.set(s.name,{name:s.name,url:s.url,category:'本期原文',lens:lenses.get(s.name)})
  const rows=[...used.values()]
  const list=(all?feeds:rows).filter(s=>(!category||category===s.category||category===s.lens)&&(s.name+' '+host(s.url)).toLowerCase().includes(query.trim().toLowerCase()))
  const pages=Math.max(1,Math.ceil(list.length/8)),current=Math.min(page,pages-1)
  return <details className="press">
    <summary><strong>信息源目录</strong><span>{rows.slice(0,5).map(s=><Mark key={s.name} source={s}/>)}</span><b>本期采用 {rows.length} · 全部订阅 {feeds.length}</b></summary>
    <div className="press-tools">
    {['本期采用','全部订阅'].map((l,i)=><button key={l} aria-pressed={all===!!i} onClick={()=>{toggle(!!i);choose('');go(0)}}>{l}</button>)}
    {all&&<select aria-label="信息源分类" value={category} onChange={e=>{choose(e.target.value);go(0)}}><option value="">全部分类</option><optgroup label="按媒体视角">{[...new Set(feeds.map(s=>s.lens).filter(Boolean))].map(l=><option key={l}>{l}</option>)}</optgroup>{[...new Set(feeds.map(s=>s.category))].map(c=><option key={c}>{c}</option>)}</select>}
    <input type="search" aria-label="搜索媒体或域名" placeholder="搜索媒体或域名" value={query} onChange={e=>{search(e.target.value);go(0)}}/></div>
    <div className="press-grid">{list.slice(current*8,current*8+8).map(s=><a key={s.url+s.name} href={s.url} target="_blank" rel="noopener noreferrer"><Mark source={s}/><div>{s.name}<small>{s.lens?s.lens+' · ':''}{s.category}{all?' · RSS':''} ↗</small></div></a>)}</div>
    <div className="press-tools"><a href="https://www.perplexity.ai/discover" target="_blank" rel="noopener noreferrer" style={{color:"var(--accent)",fontWeight:600}}>Perplexity 热点 ↗</a><span aria-live="polite">{list.length?current+1+' / '+pages:'没有匹配的信息源'}</span><button disabled={!current} onClick={()=>go(current-1)}>上一页</button><button disabled={current+1>=pages} onClick={()=>go(current+1)}>下一页</button></div>
  </details>
}

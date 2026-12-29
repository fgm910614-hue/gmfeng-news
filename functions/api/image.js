import hosts from '../../image-hosts.js';
const allowed=new Set(hosts);
const permitted=u=>allowed.has(u.hostname)||(u.hostname==='storage.googleapis.com'&&u.pathname.startsWith('/fmt-media-ecb9/v3/'));
export async function onRequestGet(context){
  let source;
  try{source=new URL(new URL(context.request.url).searchParams.get('url')||'');}catch{return new Response(null,{status:400});}
  if(source.protocol!=='https:'||!permitted(source)||source.username||source.password||source.port)return new Response(null,{status:400});
  // If a publisher cannot be fetched by the server, the browser can still load
  // the original public image. This fallback is limited to the same allowlist.
  const direct=reason=>new Response(null,{status:302,headers:{Location:source.toString(),'Cache-Control':'no-store','X-GMFENG-Image-Mode':'direct-'+reason}});
  const cache=globalThis.caches?.default,key=new Request(context.request.url);
  try{const stored=await cache?.match(key);if(stored)return stored;}catch{/* Cache availability must not break images. */}
  // The edition already contains validated copies of most upstream images.
  if(context.env?.ASSETS){
    try{
      const asset=path=>context.env.ASSETS.fetch(new URL(path,context.request.url).href);
      const edition=await (await asset('/data/news.json')).json();
      const row=edition.items.find(x=>x.image_original && new URL(x.image_original,context.request.url).href===source.href && /^\/images\/daily\/[a-z0-9-]+\.webp$/.test(x.image));
      if(row){
        const copy=await asset(row.image);
        if(copy.ok && copy.headers.get('content-type')?.startsWith('image/'))return copy;
      }
    }catch{/* Fall through to the publisher if the current edition is unavailable. */}
  }
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),8000);
  try{
    let url=source,upstream;
    for(let hops=0;hops<=3;hops++){
      upstream=await fetch(url.href,{redirect:'manual',signal:controller.signal,headers:{Accept:'image/avif,image/webp,image/*'}});
      if(![301,302,303,307,308].includes(upstream.status))break;
      const location=upstream.headers.get('location');
      if(!location||hops===3)return new Response(null,{status:502});
      url=new URL(location,url);
      if(url.protocol!=='https:'||!permitted(url)||url.username||url.password||url.port)return new Response(null,{status:400});
    }
    if(!upstream.ok)return direct('upstream');
    const type=upstream.headers.get('content-type')||'';
    if(!/^image\/(jpeg|png|webp|avif|gif)/.test(type))return new Response(null,{status:404});
    if(+(upstream.headers.get('content-length')||0)>5_000_000)return new Response(null,{status:413});
    const bytes=await upstream.arrayBuffer();if(bytes.byteLength>5_000_000)return new Response(null,{status:413});
    const response=new Response(bytes,{headers:{'Content-Type':type,'Cache-Control':'public, max-age=86400','X-Content-Type-Options':'nosniff','X-GMFENG-Image-Mode':'cached-proxy'}});
    if(cache)try{context.waitUntil(cache.put(key,response.clone()).catch(()=>{}));}catch{/* Return a valid image even when cache writes are unavailable. */}
    return response;
  }catch{return direct('fetch');}finally{clearTimeout(timer);}
}

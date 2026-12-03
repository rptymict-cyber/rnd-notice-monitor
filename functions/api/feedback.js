const ORIGINS = new Set(['https://rndnoticemonitor.pages.dev', 'https://rptymict-cyber.github.io']);
const TYPES = new Set(['관심 키워드', '관심 분야', '기능 개선', '오류 제보']);
const PUBLIC_COLUMNS = 'id, category, nickname, title, keywords, body, status, created_at';
function reply(data, status = 200, origin = '') {
  const headers = {'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff', 'Vary':'Origin'};
  if (ORIGINS.has(origin)) headers['Access-Control-Allow-Origin'] = origin;
  return new Response(JSON.stringify(data), {status, headers});
}
export function validateFeedback(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const result = {};
  for (const [key, max] of Object.entries({nickname:30,title:100,keywords:100,body:1500})) {
    if (typeof value[key] !== 'string') return null;
    result[key] = value[key].trim();
    if (result[key].length > max || /[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(result[key])) return null;
  }
  if (!result.title || !result.body || !TYPES.has(value.category) || !/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(value.id || '')) return null;
  return {...result, category:value.category, id:value.id, nickname:result.nickname || '익명'};
}
async function readSmallJson(request) {
  const reader = request.body?.getReader();
  if (!reader) throw new Error('empty');
  const chunks=[];let size=0;
  while (true) {
    const {value,done}=await reader.read();if(done)break;
    size+=value.length;if(size>10000){await reader.cancel();throw new Error('large');}chunks.push(value);
  }
  const bytes=new Uint8Array(size);let offset=0;
  for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length;}
  return JSON.parse(new TextDecoder().decode(bytes));
}
export async function onRequest({request,env}) {
  const origin=request.headers.get('Origin') || '';
  if (origin && !ORIGINS.has(origin)) return reply({error:'허용되지 않은 요청입니다.'},403);
  if (request.method==='OPTIONS') return new Response(null,{status:204,headers:{'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'GET, POST, OPTIONS','Access-Control-Allow-Headers':'Content-Type','Vary':'Origin'}});
  if (!['GET','POST'].includes(request.method)) return reply({error:'지원하지 않는 요청입니다.'},405,origin);
  if (!env.FEEDBACK_DB) return reply({error:'게시판 연결을 준비 중입니다. 잠시 후 다시 시도해 주세요.'},503,origin);
  try {
    if(request.method==='GET') {
      const before=new URL(request.url).searchParams.get('before') || '9999-12-31T23:59:59.999Z';
      if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(before))return reply({error:'목록 요청이 올바르지 않습니다.'},400,origin);
      const {results}=await env.FEEDBACK_DB.prepare(`SELECT ${PUBLIC_COLUMNS} FROM feedback WHERE hidden=0 AND created_at < ? ORDER BY created_at DESC LIMIT 51`).bind(before).all();
      const items=results.slice(0,50);
      return reply({items,next:results.length>50?items.at(-1).created_at:null},200,origin);
    }
    if(!ORIGINS.has(origin) || !(request.headers.get('Content-Type')||'').startsWith('application/json'))return reply({error:'사이트의 작성 양식을 이용해 주세요.'},403,origin);
    let item;try{item=validateFeedback(await readSmallJson(request));}catch{return reply({error:'입력 내용을 확인해 주세요.'},400,origin);}
    if(!item)return reply({error:'제목·내용 및 입력 길이를 확인해 주세요.'},400,origin);
    const existing=await env.FEEDBACK_DB.prepare(`SELECT ${PUBLIC_COLUMNS} FROM feedback WHERE id=? AND hidden=0`).bind(item.id).first();
    if(existing){
      if(['title','body','category','keywords','nickname'].some(k=>existing[k]!==item[k]))return reply({error:'새 글로 다시 시도해 주세요.'},409,origin);
      return reply({item:existing},200,origin);
    }
    const created=new Date().toISOString();
    const ip=request.headers.get('CF-Connecting-IP')||'unknown';
    const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(created.slice(0,10)+':'+ip));
    const client=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
    const cutoff=new Date(Date.now()-10*60000).toISOString();
    // One atomic conditional insert prevents simultaneous requests bypassing the cap.
    const result=await env.FEEDBACK_DB.prepare(`INSERT OR IGNORE INTO feedback (id,category,nickname,title,keywords,body,status,created_at,client_hash) SELECT ?,?,?,?,?,?,'검토 중',?,? WHERE (SELECT COUNT(*) FROM feedback WHERE client_hash=? AND created_at>?)<5`).bind(item.id,item.category,item.nickname,item.title,item.keywords,item.body,created,client,client,cutoff).run();
    if(!result.meta.changes)return reply({error:'연속 등록을 잠시 쉬어 주세요. 10분 뒤 다시 시도할 수 있습니다.'},429,origin);
    return reply({item:{...item,status:'검토 중',created_at:created}},201,origin);
  } catch {
    return reply({error:'서버 연결에 문제가 있습니다. 작성 내용은 유지되니 잠시 후 다시 시도해 주세요.'},503,origin);
  }
}

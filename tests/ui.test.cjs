const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('index.html','utf8');
function status(item,now){
  class Clock extends Date {constructor(...args){super(...(args.length?args:[now]));}static now(){return Date.parse(now);}}
  const context=vm.createContext({Date:Clock,Math});
  const code=html.slice(html.indexOf('function ddayOf('),html.indexOf('const WD='));
  vm.runInContext('const isApply=i=>["정식공고","수요조사"].includes(i.stage);'+code,context);
  context.item=item;
  return JSON.parse(vm.runInContext('JSON.stringify(statusOf(item))',context));
}
test('formal notices without either verified boundary have their own state',()=>{
  for(const partial of [{},{date:'2026-12-20'},{start:'2026-12-01'}]){
    assert.equal(status({stage:'정식공고',...partial},'2026-12-03T00:00:00Z').g,'unknown');
  }
});
test('deadline time uses KST even when browser clock is in another timezone',()=>{
  const i={stage:'정식공고',start:'2026-12-01',date:'2026-12-03',time:'18:00'};
  assert.equal(status(i,'2026-12-03T08:59:59Z').g,'soon');
  assert.equal(status(i,'2026-12-03T09:00:00Z').g,'closed');
});
test('KST day boundary and verified future application start',()=>{
  assert.equal(status({stage:'정식공고',start:'2026-12-04',date:'2026-12-20'},'2026-12-03T14:59:59Z').g,'upcoming');
  assert.equal(status({stage:'정식공고',start:'2026-12-04',date:'2026-12-20'},'2026-12-03T15:00:00Z').g,'open');
});
test('public page has no credential entry or dispatch path',()=>{
  assert.doesNotMatch(html,/prompt\(|Authorization|Bearer |dispatches|localStorage\.setItem\("rnd_gh_token"/);
  assert.match(html,/<meta name="robots" content="noindex, nofollow">/);
  assert.match(html,/26\*3600000/);
});

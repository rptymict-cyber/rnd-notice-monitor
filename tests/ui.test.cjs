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

test('field scope defaults off, preserves manual/check, and stores explicit choices',()=>{
  const nodes={};const storage={rnd_field_only:'true'};
  const context=vm.createContext({$:s=>nodes[s]||(nodes[s]={}),localStorage:{getItem:k=>storage[k]??null,setItem:(k,v)=>storage[k]=v},render:()=>{}});
  vm.runInContext(html.slice(html.indexOf('let fieldOnly=false;'),html.indexOf('function pass(')),context);
  context.item={relevant:false};
  assert.equal(vm.runInContext('fieldOnly',context),false);
  for(const item of [{relevant:true},{relevant:'check'},{manual:true,relevant:false}]){
    context.item=item;assert.equal(vm.runInContext('fieldVisible(item)',context),true);
  }
  context.item={relevant:false};assert.equal(vm.runInContext('fieldVisible(item)',context),false);
  vm.runInContext('setFieldOnly(true)',context);
  assert.equal(storage.rnd_field_only_v2,'true');
  assert.doesNotMatch(html,/id="showAllFields"/);
  assert.doesNotMatch(html.match(/\$\("#reset"\)\.onclick=.*;/)[0],/fieldOnly|setFieldOnly/);
});

test('agricultural umbrella calls survive a specific keyword selection',()=>{
  const context=vm.createContext({});
  vm.runInContext(html.slice(html.indexOf('function matchesKeyword('),html.indexOf('function setFieldOnly(')),context);
  assert.equal(vm.runInContext('matchesKeyword({coverage_priority:true},"스마트팜")',context),true);
  assert.equal(vm.runInContext('matchesKeyword({matched_keywords:[]},"스마트팜")',context),false);
});

test('failed/stale RDA paths warn even when unrelated sources succeed',()=>{
  const context=vm.createContext({});
  vm.runInContext(html.slice(html.indexOf('function criticalCoverageWarning('),html.indexOf('function renderStatus(')),context);
  const now=Date.parse('2026-12-07T05:00:00Z');
  const healthy=[{id:'rda',status:'ok',partial_failure:true,fetch_failures:0,checked_at:'2026-12-07T04:00:00Z'},{id:'iris',status:'ok',checked_at:'2026-12-07T04:00:00Z'}];
  context.now=now;context.meta={sources:healthy};
  assert.equal(vm.runInContext('criticalCoverageWarning(meta,now)',context),false);
  context.meta={sources:[healthy[0],{...healthy[1],status:'fail'}]};
  assert.equal(vm.runInContext('criticalCoverageWarning(meta,now)',context),true);
  context.meta={sources:[{...healthy[0],checked_at:'2026-12-05T04:00:00Z'},healthy[1]]};
  assert.equal(vm.runInContext('criticalCoverageWarning(meta,now)',context),true);
  context.meta={sources:[healthy[0],{...healthy[1],status:'empty',coverage_checks:[{pages:1,reported:0},{pages:1,reported:0}]}]};
  assert.equal(vm.runInContext('criticalCoverageWarning(meta,now)',context),false);
});

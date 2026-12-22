// Run against a generated demo or the published site with playwright-core.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),fs=require('node:fs');
(async()=>{
const b=await chromium.launch({channel:'msedge',headless:true});
try{
const p=await b.newPage(),errors=[];
p.setDefaultTimeout(5500);
p.on('pageerror',e=>errors.push(e.message));
const base=process.argv[2]||pathToFileURL(process.cwd()+'/dist/site/').href;
p.on('request',r=>{if(!r.url().startsWith(base)&&!r.url().startsWith('blob:'))errors.push(r.url())});
async function fit(id){
 for(const width of [390,1200]){
 await p.setViewportSize({width,height:850});
 const extra=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
 if(extra>0)errors.push([id,width,extra,await p.evaluate(()=>[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+2).slice(0,4).map(e=>e.nodeName+'#'+e.id))])
 }}
await p.goto(base+'index.html?lang=en');await fit('home');
if(process.argv[3])await p.screenshot({path:process.argv[3]});
await p.click('#safe');assert.match(await p.innerText('#total'),/^0/);
await p.click('#lang');assert.match(await p.innerText('#total'),/减少 0/);
await p.click('#compare');await p.waitForSelector('#feedback');
assert.match(await p.innerText('h1'),/整合包/);
await p.click('#language');await p.waitForFunction(()=>document.documentElement.lang.startsWith('en'));
assert.match(await p.innerText('h1'),/Upgrade/);
await p.click('a[href="diff.html#en"]');await p.waitForSelector('#feedback');
assert.match(await p.innerText('#cards'),/64/);
for(const file of ['inventory/report','unsafe/plan','unsafe/package','unsafe/diff','unsafe/report','safe/report','safe/diff']){
 for(const lang of ['en','zh']){
 await p.goto(base+file+'.html?test='+lang+'#'+lang);await p.waitForSelector('#feedback');
 await fit(file+lang);
 const tabs=p.locator('nav button');
 for(let i=0;i<await tabs.count();i++){
 await tabs.nth(i).click();
 const text=await p.innerText('main');
 if(lang==='en'&&/[一-龥]/.test(text))errors.push([file,text.match(/.{0,14}[一-龥].{0,14}/)[0]]);
 if(/undefined|NaN/.test(text))errors.push(file+' invalid data');
 }
 await p.click('#feedback');await p.selectOption('dialog select',{index:1});
 const value=await p.inputValue('dialog textarea');
 assert.equal(value.split('\n').length,3);assert.match(value,lang==='en'?/Missed asset/:/漏检/);
 assert.doesNotMatch(value,/vault|diamond|minecraft|:|\\/);
 await p.keyboard.press('Escape');
 if(await p.locator('#download,#export').count()){
 const dl=p.waitForEvent('download');await p.click('#download,#export');const f=await dl;
 if(lang==='en')assert.doesNotMatch(fs.readFileSync(await f.path(),'utf8'),/[一-龥]/)
 }
 }}
if(errors.length)console.log(errors);assert.deepEqual(errors,[]);console.log('Site and reports OK')
}finally{await b.close()}
})()

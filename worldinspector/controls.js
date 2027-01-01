(()=>{
 const en=document.documentElement.lang.startsWith('en'),t=(a,b)=>en?b:a;
 const style=document.createElement('style');
 style.textContent='header{flex-wrap:wrap;height:auto!important;gap:8px}header button,dialog button{font:inherit;font-size:14px;font-weight:600;cursor:pointer;color:#135d4c;border:1px solid #b5cdc0;background:#fff;padding:6px 13px;border-radius:10px;transition:background .15s ease,border-color .15s ease}header button:hover,dialog button:hover{background:#edf7f0;border-color:#68a388}header a{font-weight:650;font-size:14px;text-decoration:none;padding:6px 12px;border-radius:10px;background:#eaf5ee;border:1px solid #c5dfd0}header a:hover{background:#daf0e2}dialog{max-width:min(460px,86vw);border:1px solid #bdd4c7;border-radius:20px;color:#14362f;padding:26px;box-shadow:0 24px 60px rgba(8,36,32,.34)}dialog::backdrop{background:rgba(9,32,30,.64);backdrop-filter:blur(4px)}dialog textarea,dialog select{display:block;width:100%;padding:10px 12px;font:inherit;margin:12px 0;border:1px solid #b5cdc0;border-radius:10px;background:#f8fbf8}dialog a{color:#135d4c;font-weight:700;margin:0 8px}nav{flex-wrap:wrap}.num{overflow-wrap:anywhere}.row{overflow-wrap:anywhere}@media(max-width:760px){nav button{white-space:normal!important;min-width:0;overflow-wrap:anywhere}.tools>*{min-width:0;max-width:100%}header .right{display:none}}';
 document.head.append(style);
 const h=document.querySelector('header');
 if(window.wiDemo){
  const home=put(h,'a',t('返回演示','Demo home'));
  home.href='../index.html?lang='+(en?'en':'zh')+'&plan='+(location.pathname.includes('/safe/')?'safe':'unsafe')+'#demo';
  home.style.color='#145745';
 }
 const btn=(el,title,fn)=>{const b=put(el,'button',title);b.onclick=fn;return b};
 btn(h,en?'中文':'English',()=>{location.replace('#'+(en?'zh':'en'));location.reload()}).id='language';
 for(const link of document.querySelectorAll('#links a'))if(en||location.hash)link.setAttribute('href',link.getAttribute('href')+(en?'#en':'#zh'));
 const box=document.createElement('dialog');document.body.append(box);
 btn(h,t('反馈','Feedback'),()=>box.showModal()).id='feedback';
 put(box,'b',t('反馈前先核对','Review before sharing'));
 put(box,'p',t('下方仅含版本、功能和问题类型。请在 GitHub 补充脱敏步骤，不要粘贴存档、路径或报告。','Only version, feature and category are included. Add redacted steps on GitHub. Omit saves, paths and reports.'));
 const list=put(box,'select','');list.setAttribute('aria-label',t('问题类型','Category'));
 for(const label of ['False positive / 误报','Missed asset / 漏检','Usability / 使用困难','Suggestion / 建议','Works for me / 正常'])list.add(new Option(label.split(' / ')[en?0:1]));
 const draft=put(box,'textarea','');draft.readOnly=true;draft.rows=4;draft.setAttribute('aria-label',t('反馈预览','Preview'));
 const modes=['inventory','comparison','preview','mods','checkup'];
 list.onchange=()=>{draft.value='World Inspector v0.6.2\n'+(modes.includes(window.wiMode)?window.wiMode:'report')+'\n'+list.value};
 list.onchange();
 const copy=btn(box,t('复制','Copy'),async()=>{draft.select();try{await navigator.clipboard.writeText(draft.value);copy.textContent=t('已复制','Copied')}catch{copy.textContent=t('请手动复制','Copy selection manually')}});
 list.addEventListener('change',()=>copy.textContent=t('复制','Copy'));
 const link=put(box,'a',' GitHub Issues ↗ ');link.href='https://github.com/Smalljerrymouse/world-inspector/issues/new/choose';link.target='_blank';link.rel='noopener noreferrer';
 btn(box,t('关闭','Close'),()=>box.close());
})();

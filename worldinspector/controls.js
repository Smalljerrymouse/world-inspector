(()=>{
 const en=document.documentElement.lang.startsWith('en'),t=(a,b)=>en?b:a;
 const style=document.createElement('style');
 style.textContent='header{flex-wrap:wrap;height:auto!important;gap:8px;padding-block:12px}header button,dialog button{font:inherit;font-size:14px;cursor:pointer;color:#145745;border:1px solid #93b4a5;background:#fff;padding:6px 12px;border-radius:9px}dialog{max-width:min(450px,82vw);border:none;border-radius:18px;color:#193a33;padding:24px}dialog::backdrop{background:#102c28aa}dialog textarea,dialog select{display:block;width:100%;padding:10px;font:inherit;margin:12px 0;border:1px solid #91ad9e;border-radius:8px}dialog a{color:#16644d;font-weight:bold}nav{flex-wrap:wrap}.num{overflow-wrap:anywhere}.row{overflow-wrap:anywhere}@media(max-width:760px){nav button{white-space:normal!important;min-width:0;overflow-wrap:anywhere}.tools>*{min-width:0;max-width:100%}header .right{display:none}}';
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

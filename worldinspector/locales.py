"""Offline localization with separate trusted templates and inert input."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).parent
EN = json.loads((ROOT/'en.json').read_text(encoding='utf8'))
PHRASES = re.compile('|'.join(map(re.escape, sorted(EN, key=len, reverse=True))))


def translate(value, lang):
    return PHRASES.sub(lambda m: EN[m[0]], value) if lang == 'en' else value


def english(template):
    def render(match):
        raw = match[0]
        key = raw.strip()
        return raw.replace(key, EN[key]) if key in EN else raw
    return re.sub(r"""[^'"<>\n]+""", render, template).replace('zh-CN','en-US').replace('、',', ').replace('。','. ')


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',',':')).replace('<',r'\u003c')


def bilingual(template, payload, lang, mode):
    panel = (ROOT/'controls.js').read_text(encoding='utf8')
    template = template.replace('<script type="application/json" id="data">@@DATA@@</script>', '')
    template = template.replace("JSON.parse($('data').textContent)",'window.wiData')
    assert '@@DATA@@' not in template

    def page(code):
        body = english(template) if code == 'en' else template
        return body.replace('</html>', '<script>'+panel+'</script></html>')

    policy = next(line for line in template.splitlines() if 'Content-Security-Policy' in line)
    return ('<!doctype html><meta charset="utf-8">'+policy+
            '<script type="application/json" id="data">'+payload.replace('<',r'\u003c')+'</script>'+
            '<script>(()=>{const pages='+encoded({'en':page('en'),'zh':page('zh')})+
            ', labels='+encoded(EN)+', preferred='+encoded(lang)+', mode='+encoded(mode)+r""";
const lang=['en','zh'].includes(location.hash.slice(1))?location.hash.slice(1):preferred;
const data=JSON.parse(document.getElementById('data').textContent);
if(lang==='en'){
 const keys=Object.keys(labels).sort((a,b)=>b.length-a.length);
 const rx=new RegExp(keys.map(k=>k.replace(/[.*+?^{}$()|[\]\\]/g,'\\$&')).join('|'),'g');
 function walk(obj){
  if(!obj||typeof obj!=='object')return;
  for(const k in obj){
   const v=obj[k];
   if(typeof v==='string'){
    if(['location','message','reason'].includes(k))obj[k]=v.replace(rx,m=>labels[m]);
    if(k==='actual'&&['未知','未安装'].includes(v))obj[k]=labels[v];
    if(k==='player'&&v==='本地玩家')obj[k]=labels[v];
   }else walk(v);
  }
 }
 walk(data);
}
// Only write trusted app markup. User data never enters the HTML parser.
document.open();
window.wiData=data;
window.wiMode=mode;
document.write(pages[lang]);
document.close();
})();</script>""")

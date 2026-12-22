"""Conservative three-valued predicates. Never order opaque versions by text."""
import re


def numeric(text, neo=False):
    if not text or len(text)>128:
        return None
    if not neo:
        text=text.partition('+')[0]
    base,sep,pre=text.partition('-')
    if not re.fullmatch(r'\d+(?:\.\d+){0,15}',base,re.ASCII):
        return None
    parts=tuple(map(int,base.split('.')))
    release=parts+(0,)*(16-len(parts))
    if neo:
        m=re.fullmatch(r'(alpha|beta|rc)(\d*)',pre.lower())
        if sep and not m:
            return None
        return release, (['alpha','beta','rc'].index(m[1]),int(m[2] or 0)) if m else (3,0)
    if not sep:
        return release,2,()
    if not pre:
        return release,0,()
    if not re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*',pre):
        return None
    return release,1,tuple((0,int(v)) if v.isdecimal() else (1,v) for v in pre.split('.'))


def combine(values,any_of=False):
    if any_of in values:
        return any_of
    return None if None in values or not values else not any_of


def fabric(v,term):
    if term=='*':
        return True
    if re.fullmatch(r'\d+(?:\.\d+)*\.[xX*]',term):
        prefix=term.split('.')[:-1]
        return numeric(v)[0][:len(prefix)]==tuple(map(int,prefix)) if numeric(v) else None
    m=re.fullmatch(r'(<=|>=|=|<|>|\^|~)?([^<>=~^|*]+)',term)
    if not m:
        return None
    op,ref=m[1] or '=',m[2]
    a,b=numeric(v),numeric(ref)
    if not a or not b:
        return v==ref if op=='=' and v else None
    return {'<':a<b,'>':a>b,'<=':a<=b,'>=':a>=b,'=':a==b,
            '~':a>=b and a[0][:2]==b[0][:2],'^':a>=b and a[0][0]==b[0][0]}[op]


def matches(loader,version,rule):
    if isinstance(rule,list):
        if loader!='fabric' or not all(isinstance(x,str) for x in rule):
            return None
        return combine([matches(loader,version,x) for x in rule],True)
    if not isinstance(rule,str) or not version or '$' in version or len(rule)>512:
        return None
    q=rule.strip()
    if q=='*':
        return True
    if loader=='fabric':
        parts=[fabric(version,t) for t in q.split()]
        return None if None in parts else combine(parts)
    if len(q)<3 or q[0] not in '[(' or q[-1] not in '])':
        return None
    bounds=q[1:-1].split(',')
    a=numeric(version,True)
    if len(bounds)==1 and q[0]+q[-1]=='[]':
        b=numeric(bounds[0].strip(),True)
        return a==b if a and b else None
    if len(bounds)!=2 or not a:
        return None
    lo,hi=map(str.strip,bounds)
    x,y=numeric(lo,True),numeric(hi,True)
    if (lo and not x) or (hi and not y) or not (lo or hi) or (x and y and x>y):
        return None
    return (not lo or a>x or (q[0]=='[' and a==x)) and (not hi or a<y or (q[-1]==']' and a==y))

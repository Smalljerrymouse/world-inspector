"""Compare saved quantities. Matching opposing deltas cannot prove item identity."""
from collections import Counter, defaultdict
from pathlib import Path
import re

from .core import VERSION, scan


def location_key(row):
    # Ignore slot indices at every level, retain the nested container types.
    nested = tuple(re.sub(r'\[\d+\]$', '', part) for part in row['path'].split(' › ')[1:])
    return (row['kind'], row['dimension'], tuple(row['pos'] or ()), row['host'],
            row['player'], nested)


def index(snapshot):
    result = defaultdict(Counter)
    for row in snapshot['items']:
        key=location_key(row)
        result[row['item']][key] += row['count']
    return result


def coverage_notes(a, b):
    notes = []
    if a['dataVersion'] != b['dataVersion']:
        notes.append('数据版本不同，物品 ID 或存储格式可能变化')
    if set(a['dimensions']) != set(b['dimensions']):
        notes.append('两侧维度列表不同')
    left, right = a['coverage'], b['coverage']
    if sorted(left['players']) != sorted(right['players']):
        notes.append('玩家记录集合不同，请检查 playerdata 和内嵌玩家数据')
    old, new = left['chunks'], right['chunks']
    for k in sorted(old.keys() | new.keys()):
        x, y = int(old.get(k,'0'),16), int(new.get(k,'0'),16)
        if x != y:
            notes.append(f'{k} 覆盖变化，前档独有 {(x & ~y).bit_count()} 个区块，后档独有 {(y & ~x).bit_count()} 个')
    return notes


def compare(a, b, *, extra=()):
    notes = list(extra) + coverage_notes(a,b)
    warnings = len(notes) + sum(x['stats']['warnings'] for x in (a,b))
    issues = [dict(location='覆盖核对',message=n) for n in notes[:500]]
    for label, snap in [('前档',a),('后档',b)]:
        issues.extend(dict(location=label+' / '+i['location'],message=i['message'])
                      for i in snap['issues'])
    left, right = index(a), index(b)
    items = []
    for item in sorted(left.keys() | right.keys()):
        old, new = left[item], right[item]
        locs = []
        for key in sorted(old.keys() | new.keys()):
            change = new[key]-old[key]
            if not change:
                continue
            kind, dimension, pos, host, player, nested = key
            locs.append(dict(kind=kind,dimension=dimension,pos=list(pos) or None,
                             host=host,player=player,nested=list(nested),
                             before=old[key],after=new[key],delta=change))
        if not locs:
            continue
        before, after = old.total(), new.total()
        out = sum(-x['delta'] for x in locs if x['delta'] < 0)
        possible = min(out,out+after-before)
        pattern = 'none'
        if warnings:
            pattern, possible = 'review', 0
        elif possible:
            pattern = 'single' if len(locs)==2 else 'multiple'
        items.append(dict(item=item,before=before,after=after,delta=after-before,
                          locations=sorted(locs,key=lambda x:x['delta']),
                          possible=possible,pattern=pattern))
    blocks = []
    for dim in sorted(a['dimensions'].keys() | b['dimensions'].keys()):
        old, new = a['dimensions'].get(dim,{}), b['dimensions'].get(dim,{})
        for name in sorted(old.keys() | new.keys()):
            x,y = old.get(name,0), new.get(name,0)
            if x != y:
                blocks.append(dict(item=name,dimension=dim,before=x,after=y,delta=y-x))
    def summary(snap):
        return dict(dataVersion=snap['dataVersion'],stats=snap['stats'],
                    total=sum(i['count'] for i in snap['items']))
    stats = dict(warnings=warnings,possible=sum(i['possible'] for i in items),
                 decreased=sum(max(0,-i['delta']) for i in items),
                 increased=sum(max(0,i['delta']) for i in items))
    return dict(version=VERSION,mode='comparison',before=summary(a),after=summary(b),
                items=items,blocks=blocks,issues=issues[:500],stats=stats)


def inspect_pair(before, after, progress=None):
    if Path(before).samefile(after):
        raise ValueError('请选择两个不同的世界副本，前档在先')
    def read(path, label):
        context = {}
        def step(i,n,msg):
            if progress:
                progress(i,n,label+' · '+msg)
        return scan(path, step, context=context),context['seed']
    a,x = read(before,'前档 1/2')
    b,y = read(after,'后档 2/2')
    return compare(a,b,extra=origin_notes(x,y))


def origin_notes(x,y):
    reason = []
    if x is None or y is None:
        reason.append('无法核对世界种子，请确认两份存档属于同一世界')
    elif x != y:
        reason.append('世界种子不同，请核对存档来源')
    return reason

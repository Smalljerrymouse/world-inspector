"""Read-only namespace exposure, not a simulation of registry or loader behaviour."""
from collections import Counter
import re
from .core import VERSION


def parse_targets(text):
    names = {part.strip() for part in text.split(',')}
    if any(not re.fullmatch('[a-z0-9_.-]+',v) or v in ('minecraft','player') for v in names):
        raise ValueError('请输入模组命名空间，用英文逗号分隔，不含 minecraft、player 或物品 ID')
    return sorted(names)


def namespace(value):
    return value.partition(':')[0] if ':' in value else ''


def references(row):
    yield 'item',row['item']
    yield 'host',row['host']
    if row.get('entity'):
        yield 'blockEntity',row['entity']
    for part in row['path'].split(' › ')[1:]:
        yield 'nested',part.partition('[')[0]
    yield 'dimension',row['dimension']


def candidates(snapshot):
    pool = {namespace(k) for k in snapshot['dimensions']}
    for table in ('dimensions','entities'):
        for group in snapshot.get(table,{}).values():
            pool.update(namespace(k) for k in group)
    for row in snapshot['items']:
        pool.update(namespace(value) for _,value in references(row))
    return sorted(pool-{'','player','minecraft'})


def preview(snapshot, targets):
    targets = parse_targets(','.join(targets))
    selected = set(targets)
    items, blocks, entities = [], [], []
    players = set()
    stats = Counter(direct=0,rescue=0,targetBlocks=0,targetEntities=0,playersRisk=0,
                    warnings=snapshot['stats']['warnings'])
    issues = []
    for missing in sorted(selected-set(candidates(snapshot))):
        issues.append(dict(location=missing,message='已读资产没有匹配记录，请核对命名空间和扫描范围'))
        stats['warnings'] += 1
    for row in snapshot['items']:
        matches = [dict(type=k,id=v) for k,v in references(row) if namespace(v) in selected]
        if not matches:
            continue
        category = 'direct' if namespace(row['item']) in selected else 'rescue'
        items.append(dict(row,category=category,matches=matches))
        stats[category] += row['count']
        if row['player']:
            players.add(row['player'])
    items.sort(key=lambda i:(i['category']!='rescue',i['dimension'],i['player'],
                             i['pos'] or [],i['host'],i['path']))
    stats['playersRisk'] = len(players)
    for dim,group in snapshot['dimensions'].items():
        for name,n in sorted(group.items()):
            if namespace(name) in selected:
                positions = snapshot.get('samples',{}).get(dim,{}).get(name,[])
                blocks.append(dict(dimension=dim,item=name,count=n,positions=positions))
                stats['targetBlocks'] += n
    for dim,group in snapshot.get('entities',{}).items():
        for name,info in sorted(group.items()):
            if namespace(name) in selected:
                entities.append(dict(dimension=dim,item=name,**info))
                stats['targetEntities'] += info['count']
    return dict(version=VERSION,mode='preview',targets=targets,dataVersion=snapshot['dataVersion'],
                stats=dict(stats),scan=snapshot['stats'],items=items,blocks=blocks,entities=entities,
                dimensionsRisk=sorted(d for d in snapshot['dimensions'] if namespace(d) in selected),
                issues=(issues+snapshot['issues'])[:500])

"""One offline upgrade assessment. The input worlds are each scanned once."""
from collections import Counter
from pathlib import Path

from .core import VERSION, scan
from .diff import compare, location_key, origin_notes
from .mods import inspect_mods
from .preview import preview, candidates, parse_targets


def exposure(snapshot, ids):
    if ids:
        return preview(snapshot,ids)
    return dict(mode='preview',version=VERSION,targets=[],items=[],blocks=[],entities=[],
                dataVersion=snapshot['dataVersion'],scan=snapshot['stats'],issues=snapshot['issues'],
                stats=dict(direct=0,rescue=0,playersRisk=0,targetBlocks=0,targetEntities=0,
                           warnings=snapshot['stats']['warnings']),dimensionsRisk=[])


def locations(plan):
    amounts=Counter()
    rows={}
    for row in plan['items']:
        key=(row['item'],location_key(row),row['category'])
        amounts[key]+=row['count']
        if key not in rows:
            rows[key]=dict(item=row['item'],category=row['category'],host=row['host'],
                           kind=row['kind'],dimension=row['dimension'],pos=row['pos'],
                           player=row['player'],nested=list(key[1][-1]),storage=row.get('storage'),
                           reasons=row['matches'])
    return amounts,rows


def reconcile(a,b,ids,notes=()):
    plan=exposure(a,ids)
    left,rows=locations(plan)
    diff=remaining=None
    right=Counter()
    elsewhere=Counter()
    destinations={}
    untracked=None
    if b is not None:
        diff=compare(a,b,extra=notes)
        later=exposure(b,ids)
        right,new_rows=locations(later)
        rows.update({key:v for key,v in new_rows.items() if key not in rows})
        remaining={k:v for k,v in later['stats'].items() if k!='warnings'}
        if not diff['stats']['warnings']:
            # Only infer an individual destination for a single source and single sink.
            # For mixed changes the whole-item upper bound remains in the diff.
            untracked=0
            prior=Counter()
            for (name,key,category),n in left.items():
                prior[name,key]+=n
            for change in diff['items']:
                name=change['item']
                hit=0
                for loc in change['locations']:
                    if loc['delta']>=0:
                        continue
                    key=(loc['kind'],loc['dimension'],tuple(loc['pos'] or ()),loc['host'],
                         loc['player'],tuple(loc['nested']))
                    hit+=min(-loc['delta'],prior[name,key])
                    if change['pattern']=='single' and prior[name,key]==loc['before']:
                        elsewhere[name,key]=change['possible']
                        destinations[name,key]=next(x for x in change['locations'] if x['delta']>0)
                untracked+=max(0,-change['delta']-hit)
    players={}
    tracked=[]
    for key,row in rows.items():
        pre=left[key]
        post=right[key] if b is not None else None
        n=None
        if untracked is not None:
            n=min(max(0,pre-post),elsewhere[key[:2]])
            elsewhere[key[:2]]-=n
        tracked.append(dict(row,before=pre,after=post,elsewhere=n,
                            destination=destinations.get(key[:2]) if n else None))
        if row['player']:
            player=players.setdefault(row['player'],dict(id=row['player'],before=0,
                                     after=0 if b is not None else None,inventory=0,ender=0))
            player['before']+=pre
            player['ender' if row['host']=='player:ender_chest' else 'inventory']+=pre
            if b is not None:
                player['after']+=post
    tracked.sort(key=lambda row:(row['category']!='rescue',row['before']==0,-row['before']))
    return dict(plan=plan,tracked=tracked,players=list(players.values()),remaining=remaining,
                untracked=untracked,diff=diff)


def checkup(folder,cfg,*,world,target=None,post=None,watch=(),exclude=(),next_cfg=None,progress=None):
    if not world:
        raise ValueError('综合体检需要升级前的世界副本')
    if post and Path(world).samefile(post):
        raise ValueError('前后档请选择两个不同的世界副本')
    if not (target or exclude or next_cfg or watch or post):
        raise ValueError('请选择新版 mods、模拟移除、目标环境、关注范围或后档')
    manual=parse_targets(','.join(watch)) if watch else []
    def step(i,n,msg):
        if progress:
            progress(i,n,msg)
    step(0,1,'核对两套模组清单')
    package=inspect_mods(folder,cfg,target=target,exclude=exclude,next_cfg=next_cfg)
    changes=package['changes']
    removed=[x['id'] for x in changes if not x['after']]
    changed=[x['id'] for x in changes if x['after'] and x['before']]
    added=[x['id'] for x in changes if not x['before']]
    def read(path,label):
        context={}
        data=scan(path,lambda i,n,m:step(i,n,label+' · '+m),context=context,collect=True)
        return data,context
    a,ctx=read(world,'前档')
    # Include actual asset namespaces of modules with broken dependency chains.
    indirect=sorted(set(package['affected']) & set(candidates(a)))
    ids=sorted(set(removed+changed+manual+indirect)-{'minecraft','player'})
    notes=[]
    def game_check(context,config,label):
        if config.get('mc') and context.get('game') and config['mc']!=context['game']:
            notes.append(label+'存档版本与所填 Minecraft 版本不同，请核对输入')
    game_check(ctx,cfg,'前档')
    b=None
    other={}
    if post:
        b,other=read(post,'后档')
        notes.extend(origin_notes(ctx.get('seed'),other.get('seed')))
        game_check(other,package['environment'],'后档')
    step(0,1,'核对库存与影响位置')
    result=reconcile(a,b,ids,notes)
    plan=result['plan']
    diff=result['diff']
    # A missing namespace is a scope note, not a read failure in the world diff.
    absent=sorted(set(ids)-set(candidates(a)))
    read_warnings=diff['stats']['warnings'] if diff else a['stats']['warnings']+len(notes)
    issues=list(package['issues'])
    if absent:
        issues.append(dict(location='命名空间核对',
                           message=f'{len(absent)} 个 ID 未发现同名资产，可能是库或内嵌模块，请核对实际命名空间。'+'、'.join(absent)))
    if diff:
        issues.extend(diff['issues'])
    else:
        issues.extend(dict(location='版本核对',message=x) for x in notes)
        issues.extend(a['issues'])
    stats=dict(plan['stats'],errors=package['stats']['errors'],
               warnings=package['stats']['warnings']+int(bool(absent))+read_warnings)
    status=('blocked' if stats['errors'] else 'incomplete' if read_warnings or package['issues']
            else 'review' if stats['warnings'] or ids or (diff and (diff['items'] or diff['blocks']))
            else 'verify')
    step(1,1,'生成综合体检报告')
    return dict(mode='checkup',version=VERSION,status=status,package=package,
                stats=stats,removed=removed,changed=changed,added=added,manual=manual,
                indirect=indirect,issues=issues,gameBefore=ctx.get('game'),gameAfter=other.get('game'),
                storageBefore=a['storage'],storageAfter=b['storage'] if b is not None else None,
                **result)

"""Compare declared requirements and trace reverse dependencies without loading mods."""
from collections import defaultdict, deque
from .core import VERSION, scan
from .manifests import read_folder
from .preview import preview
from .versions import matches

REQUIRED={'depends','required'}
NEGATIVE={'breaks','incompatible','conflicts','discouraged'}


def verdict(role,found,compatible,ambiguous):
    if ambiguous:
        return 'review','提供者不唯一'
    if not found:
        if role in REQUIRED:
            return 'error','缺少必需依赖'
        if role in NEGATIVE:
            return 'ok','未安装冲突对象'
        return ('warn','缺少推荐依赖') if role=='recommends' else ('optional','可选项未安装')
    if compatible is None:
        return 'review','未知版本或范围，需核对'
    if role in NEGATIVE:
        if compatible:
            return ('error' if role in ('breaks','incompatible') else 'warn'),'命中冲突范围'
        return 'ok','未命中冲突'
    if compatible:
        return 'ok','符合声明'
    if role in ('suggests','recommends'):
        return 'warn','建议版本不符'
    return 'error','已装可选项版本不符' if role=='optional' else '版本不符'


def evaluate(mods,cfg,notes):
    platform={'minecraft':cfg.get('mc'),'java':cfg.get('java')}
    if cfg['loader']=='fabric':
        platform['fabricloader']=cfg.get('platform')
    else:
        platform.update(neoforge=cfg.get('platform'),fml=cfg.get('fml'))
    pool=defaultdict(list)
    for m in mods:
        for k in {m['id'],*m['aliases']}:
            pool[k].append(m)
    # Versions read from META-INF/jars in the corresponding Fabric Loader releases.
    bundled={'0.16.12':'0.4.1','0.19.3':'0.5.4','0.20.1':'0.5.5'}
    if cfg['loader']=='fabric' and 'mixinextras' not in pool:
        loader=cfg.get('platform')
        if matches('fabric',loader,'>=0.15') is not False:
            platform['mixinextras']=bundled.get(loader)

    def candidates(key,items):
        return (len(items)>1 and all(x['id']==key for x in items)
                and sum(not x['nested'] for x in items)<=1)

    # Only propagate required edges from roots with unambiguous providers.
    required={m['id'] for m in mods if not m['nested']}
    queue=deque(required)
    while queue:
        providers=pool[queue.popleft()]
        if len(providers)!=1:
            continue
        for target,role,_ in providers[0]['deps']:
            options=pool.get(target,[])
            if role in REQUIRED and len(options)==1 and options[0]['id'] not in required:
                required.add(options[0]['id'])
                queue.append(options[0]['id'])
    edges=[]
    for key,providers in sorted(pool.items()):
        if len(providers)>1:
            hard=sum(not m['nested'] and m['id']==key for m in providers)>1
            shared=candidates(key,providers)
            edges.append(dict(owner=key,target=key,provider=key,role='duplicate',rule='—',
                              actual=', '.join(m['version'] for m in providers),
                              level='error' if hard else 'info' if shared else 'review',
                              reason='重复 ID' if hard else '内嵌候选，实际选择由加载器决定' if shared else '多个候选提供者'))
    for m in mods:
        for target,role,rule in m['deps']:
            choices=pool.get(target,[])
            env=target in platform
            provider=choices[0]['id'] if len(choices)==1 and not env else target
            version=platform[target] if env else choices[0]['version'] if len(choices)==1 else None
            check=matches(cfg['loader'],version,rule)
            ambiguous=len(choices)+int(env)>1
            if not env and candidates(target,choices):
                results={matches(cfg['loader'],c['version'],rule) for c in choices}
                version=', '.join(sorted({c['version'] for c in choices}))
                ambiguous=len(results)!=1
                check=None if ambiguous else results.pop()
            # FML VersionSupportMatrix, restricted to the verified source versions.
            fallback={'minecraft':'1.21','neoforge':'21.0.166'}.get(target)
            override=(check is False and cfg['loader']=='neoforge' and cfg.get('mc')=='1.21.1'
                      and cfg.get('fml') in ('4.0.39','4.0.45') and fallback
                      and matches('neoforge',fallback,rule))
            level,why=verdict(role,env or bool(choices),True if override else check,ambiguous)
            if override and not ambiguous:
                why+=' · FML 兼容规则 '+fallback
            if (check is False and fallback and cfg['loader']=='neoforge'
                    and cfg.get('mc')=='1.21.1' and cfg.get('fml') not in ('4.0.39','4.0.45')
                    and matches('neoforge',fallback,rule)):
                level,why='review','请核对该 FML 版本的兼容规则'
            if target=='mixinextras' and env:
                why+=' · Fabric Loader 内嵌版本需与实际安装核对'
            if (level=='error' and cfg['loader']=='fabric' and m['nested']
                    and (m['id'] not in required or len(pool[m['id']])>1)):
                level,why='review','内嵌候选是否启用待核实 · '+why
            edges.append(dict(owner=m['id'],target=target,provider=provider,role=role,rule=rule,
                              actual=version or ('未知' if env or choices else '未安装'),level=level,reason=why))
    rank=['error','review','warn','info','optional','ok']
    edges.sort(key=lambda e:(rank.index(e['level']),e['owner'],e['target']))
    errors=[e for e in edges if e['level']=='error']
    return dict(errors=len(errors),warnings=len(notes)+sum(e['level'] in ('review','warn') for e in edges),
                mods=len(mods)),edges


def impacted(edges):
    reverse=defaultdict(set)
    bad={}
    for e in edges:
        if e['role'] in REQUIRED:
            reverse[e['provider']].add(e['owner'])
        if e['level']=='error':
            bad.setdefault(e['owner'],[e['owner'],e['target']])
    queue=deque(sorted(bad))
    while queue:
        upstream=queue.popleft()
        for name in sorted(reverse[upstream]):
            if name in bad:
                continue
            queue.append(name)
            route=bad[upstream]
            bad[name]=[name]+(route if len(route)<60 else route[:55]+['…']+route[-2:])
    return bad


def differences(old,new):
    def versions(mods):
        table=defaultdict(list)
        for m in mods:
            table[m['id']].append(m['version'])
        return {k:sorted(v) for k,v in table.items()}
    a,b=versions(old),versions(new)
    return [dict(id=k,before=a.get(k,[]),after=b.get(k,[])) for k in sorted(a.keys()|b.keys())
            if a.get(k)!=b.get(k)]


def inspect_mods(folder,cfg,*,target=None,exclude=(),world=None,next_cfg=None):
    if cfg.get('loader') not in ('fabric','neoforge') or cfg.get('side','server') not in ('client','server'):
        raise ValueError('加载器或运行端不支持')
    if next_cfg and set(next_cfg)-{'mc','java','platform','fml'}:
        raise ValueError('升级比较必须使用相同加载器类型与运行端')
    if target and exclude:
        raise ValueError('请选择升级对比或移除预演中的一种')
    old,base_notes,ignored=read_folder(folder,cfg)
    before,first=evaluate(old,cfg,base_notes)
    new_cfg=dict(cfg,**(next_cfg or {}))
    if target:
        new,notes,ignored=read_folder(target,new_cfg)
    else:
        new,notes=old,list(base_notes)
        if exclude:
            roots={m['root'] for m in old if (not m['nested'] or m['carrier']) and m['id'] in exclude}
            missing=set(exclude)-{m['id'] for m in old if not m['nested'] or m['carrier']}
            if missing:
                raise ValueError('未找到顶层模组 ID '+', '.join(sorted(missing)))
            new=[m for m in old if m['root'] not in roots]
    comparison=bool(target or exclude or next_cfg)
    stats,edges=evaluate(new,new_cfg,notes)
    changes=differences(old,new)
    def key(e):
        return (e['owner'],e['target'],e['role'])
    def failures(rows):
        return {key(e) for e in rows if e['level']=='error'}
    old_errors,new_errors=failures(first),failures(edges)
    for e in edges:
        e['new']=comparison and e['level']=='error' and key(e) not in old_errors
    resolved=[e for e in first if e['level']=='error' and key(e) not in new_errors]
    stats.update(newErrors=len(new_errors-old_errors),resolved=len(resolved))
    def rules(rows):
        out=defaultdict(list)
        for e in rows:
            if e['role']!='duplicate':
                out[key(e)].append(e['rule'])
        return out
    a,b=rules(first),rules(edges)
    delta=[dict(owner=k[0],target=k[1],role=k[2],before=a.get(k,[]),after=b.get(k,[]))
           for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]
    issues=[dict(location='目标包',message=x) for x in notes]
    if target:
        issues.extend(dict(location='原包',message=x) for x in base_notes)
        stats['warnings']+=len(base_notes)
    assets=None
    if world:
        ids=[x['id'] for x in changes if x['before'] and x['id'] not in ('minecraft','player')]
        if ids:
            assets=preview(scan(world,collect=True),ids)
            stats['warnings']+=assets['stats']['warnings']
            issues.extend(assets['issues'])
        else:
            issues.append(dict(location='世界关联',message='没有移除或版本变动的原模组 ID，跳过世界扫描'))
            stats['warnings']+=1
    paths=impacted(edges)
    return dict(mode='mods',version=VERSION,config=cfg,environment=new_cfg,comparison=comparison,
                stats=stats,before=before,mods=[{k:v for k,v in m.items() if k!='deps'} for m in new],
                edges=edges,affected=sorted(paths),paths=paths,resolved=resolved,changes=changes,rules=delta,
                issues=issues,ignored=ignored,assets=assets)

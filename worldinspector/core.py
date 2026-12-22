"""Read-only Java world inventory. No registry loading, command execution or world writes."""
from collections import Counter
from pathlib import Path
import hashlib
import math
import re
import struct

from .storage import Storage
from .nbt import ERRORS, dat, linked, region

VERSION = '0.6.1'
AIR = {'minecraft:air','minecraft:cave_air','minecraft:void_air'}
DIM = {'.':'minecraft:overworld','DIM-1':'minecraft:the_nether','DIM1':'minecraft:the_end'}


def sequence(value):
    if not isinstance(value,list):
        raise ValueError('预期列表')
    return value


def identifier(value):
    if not isinstance(value,str) or not re.fullmatch('[a-z0-9_.-]+:[a-z0-9_.\\-/]+',value):
        raise ValueError('资源 ID 不完整')
    return value


def section_data(states):
    palette = [identifier(b['Name']) for b in sequence(states['palette'])]
    if len(palette)==1:
        return Counter({palette[0]:4096}), lambda i:palette[0]
    if not 1 < len(palette) <= 4096:
        raise ValueError('方块调色板大小异常')
    bits = max(4,(len(palette)-1).bit_length())
    per = 64//bits
    n = (4096+per-1)//per
    longs = struct.unpack(f'>{n}Q',states['data'])
    mask = (1<<bits)-1
    def at(i):
        return palette[(longs[i//per] >> ((i%per)*bits)) & mask]
    # Most terrain repeats packed words. Decode each distinct word once per section.
    counts = Counter()
    for word,times in Counter(longs[:4096//per]).items():
        for _ in range(per):
            counts[palette[word & mask]] += times
            word >>= bits
    for i in range(4096-4096%per,4096):
        counts[at(i)] += 1
    return counts, at


class Inventory:
    def __init__(self, collect=True):
        self.storage=Storage(self)
        self.collect=collect
        self.samples={}
        self.entities={}
        self.coverage = dict(players=[], chunks={})
        self.items = []
        self.blocks = Counter()
        self.dimensions = {}
        self.issues = []
        self.stats = Counter(files=0, chunks=0, entity_chunks=0, players=0, warnings=0,empty_entities=0)
        self.seen_entities = set()
        self.seen_blocks = set()

    def warn(self, where, why):
        self.stats['warnings'] += 1
        if len(self.issues)<500:
            self.issues.append({'location':where,'message':str(why)[:250] if not isinstance(why,OSError)
                                else '无法读取文件或目录'})

    def stacks(self, stacks, source, path, depth=0, component=False):
        if depth>16:
            raise ValueError('嵌套超过 16 层')
        slots=set()
        for i,entry in enumerate(sequence(stacks)):
            label=f'{path}[{i}]'
            try:
                slot=entry.get('slot' if component else 'Slot',i)
                if not isinstance(slot,int) or slot in slots:
                    raise ValueError('槽位重复或无效')
                slots.add(slot)
                item=entry['item'] if component else entry
                if not item:
                    continue
                label=f'{path}[{slot}]'
                name=identifier(item['id'])
                if name=='minecraft:air':
                    continue
                amount=item.get('count',item.get('Count',1))
                if not isinstance(amount,int) or amount<=0:
                    raise ValueError('物品数量无效')
                self.items.append(dict(source,item=name,count=amount,path=label))
                if source.get('storage'):
                    self.storage.counts[source['storage']]+=amount
                components=item.get('components',{})
                parent=f'{label} › {name}'
                nested=item.get('tag',{}).get('BlockEntityTag',{})
                special=any(k in components for k in ('ae2:storage_cell_inv',
                            'refinedstorage:storage_reference','sophisticatedcore:storage_uuid'))
                if special and ('minecraft:container' in components or 'Items' in nested):
                    self.warn(parent,'普通容器和私有库存同时存在，只统计已识别的私有格式')
                elif 'minecraft:container' in components:
                    self.stacks(components['minecraft:container'],source,parent,depth+1,True)
                    if nested.get('Items'):
                        self.warn(parent,'存在两种嵌套格式，仅统计组件')
                elif 'Items' in nested:
                    self.stacks(nested['Items'],source,parent,depth+1)
                if special and 'minecraft:bundle_contents' in components:
                    self.warn(parent,'收纳袋和私有库存同时存在，跳过收纳袋副本')
                elif 'minecraft:bundle_contents' in components:
                    self.stacks(components['minecraft:bundle_contents'],source,parent,depth+1)
                elif name=='minecraft:bundle' and 'Items' in item.get('tag',{}):
                    self.stacks(item['tag']['Items'],source,parent,depth+1)
                self.storage.item(name,components,source,parent,depth+1)
                if item.get('ForgeCaps') or item.get('neoforge:attachments'):
                    self.warn(parent,'自定义附加数据未解析')
            except ERRORS as e:
                self.warn(f"{source['dimension']} {source['pos']} {label}",e)

    def player(self, p, alias):
        self.coverage['players'].append(alias)
        self.stats['players']+=1
        for key,host in [('Inventory','player:inventory'),('EnderItems','player:ender_chest')]:
            source=dict(kind='player',dimension='playerdata',host=host,pos=None,player=alias)
            self.stacks(p.get(key,[]),source,alias+' / '+key)
        if 'Inventory' not in p:
            self.warn(alias,'玩家缺少 Inventory')

    def container(self, obj, src):
        where=f"{src['dimension']} {src['pos']} {src['host']}"
        if 'LootTable' in obj:
            self.warn(where,'未开启的战利品表，未推算内容')
        inv=obj.get('Inventory')
        private=bool(obj.get('ForgeCaps') or obj.get('neoforge:attachments'))
        if private:
            self.warn(where,'存在未解析的自定义附加数据，请另查私有存储')
        if 'Items' in obj:
            self.stacks(obj['Items'],src,'Items')
            if inv:
                self.warn(where,'存在多套库存，仅统计 Items')
        elif isinstance(inv,dict) and 'Items' in inv:
            self.stacks(inv['Items'],src,'Inventory.Items')
        elif isinstance(inv,list):
            self.stacks(inv,src,'Inventory')
        elif inv:
            self.warn(where,'发现未适配的存储数据')
        elif self.storage.block(obj,src):
            return
        elif not private and not src['host'].startswith('minecraft:'):
            self.warn(where,'模组对象无已知库存字段，未判定是否有库存')

    def terrain(self, c, dim, x, z):
        if (c.get('xPos'),c.get('zPos'))!=(x,z):
            raise ValueError('地形区块坐标不符')
        lookup={}
        if 'sections' not in c:
            if c.get('Status','').split(':')[-1] in ('empty','structure_starts','structure_references','biomes'):
                return
            raise ValueError('没有现代区段数据')
        for sec in sequence(c['sections']):
            if 'block_states' not in sec:
                continue
            sy=sec['Y']
            if sy in lookup:
                raise ValueError('重复区段')
            counts,lookup[sy]=section_data(sec['block_states'])
            for key,count in counts.items():
                if key not in AIR:
                    self.blocks[key]+=count
                    self.dimensions[dim][key]+=count
            if self.collect:
                # Decode only until the bounded sample for each mod block is full.
                samples=self.samples.setdefault(dim,{})
                need={k for k in counts if not k.startswith('minecraft:') and
                      len(samples.setdefault(k,[]))<8}
                if need:
                    at=lookup[sy]
                    remain={k:min(counts[k],8-len(samples[k])) for k in need}
                    for i in range(4096):
                        name=at(i)
                        if name in remain:
                            samples[name].append([x*16+i%16,sy*16+i//256,z*16+(i//16)%16])
                            remain[name]-=1
                            if not remain[name]:
                                del remain[name]
                                if not remain:
                                    break
        for obj in sequence(c.get('block_entities',[])):
            try:
                a,b,d=(obj[k] for k in 'xyz')
                key=(dim,a,b,d)
                if key in self.seen_blocks or (a//16,d//16)!=(x,z):
                    raise ValueError('重复或错位的方块实体')
                self.seen_blocks.add(key)
                host=lookup[b//16]((b%16)*256+(d%16)*16+a%16)
                if host in AIR:
                    self.warn(str(key),'方块实体对应空气，需复核')
                self.container(obj,dict(kind='block',dimension=dim,pos=[a,b,d],host=host,
                                        entity=identifier(obj['id']),player=''))
            except ERRORS as e:
                self.warn(f'{dim} 区块 {x},{z} 方块实体',e)

    def entity(self, obj, dim):
        uid=obj.get('UUID')
        if uid is not None:
            if not isinstance(uid,memoryview) or len(uid)!=16:
                raise ValueError('UUID 格式无效')
            key=(dim,bytes(uid))
            if key in self.seen_entities:
                raise ValueError('重复实体，跳过')
            self.seen_entities.add(key)
        host=identifier(obj['id'])
        pos=obj['Pos']
        if len(pos)!=3 or not all(math.isfinite(a) for a in pos):
            raise ValueError('实体坐标无效')
        if self.collect and not host.startswith('minecraft:'):
            group=self.entities.setdefault(dim,{}).setdefault(host,dict(count=0,positions=[]))
            group['count']+=1
            if len(group['positions'])<8:
                group['positions'].append(pos)
            if not any(k in obj for k in ('Items','Inventory','Item')):
                self.warn(f'{dim} {host} {pos}','模组实体无已知库存字段，需核对私有存储')
        source=dict(kind='entity',dimension=dim,pos=pos,host=host,player='')
        if 'Items' in obj or 'Inventory' in obj or host.endswith(('minecart','chest_boat')):
            self.container(obj,source)
        if obj.get('Item'):
            self.stacks([obj['Item']],source,'Item')
        for passenger in obj.get('Passengers',[]):
            self.entity(passenger,dim)

    def visit(self,p,dim,kind,rx,rz):
        self.stats['files']+=1
        def issue(at,why):
            self.warn(f'{dim} / {kind} / {p.name} / {at}',why)
        try:
            if kind=='entities' and p.stat().st_size==0:
                self.stats['empty_entities']+=1
                return
            mask=0
            for x,z,c in region(p,rx,rz,issue):
                try:
                    if kind=='region':
                        self.terrain(c,dim,x,z)
                        self.stats['chunks']+=1
                    else:
                        if 'Position' in c and struct.unpack('>ii',c['Position'])!=(x,z):
                            raise ValueError('实体区块坐标不符')
                        for obj in sequence(c['Entities']):
                            try:
                                self.entity(obj,dim)
                            except ERRORS as e:
                                issue(f'{x},{z}',e)
                        self.stats['entity_chunks']+=1
                    mask |= 1 << ((z % 32)*32 + x % 32)
                except ERRORS as e:
                    issue(f'{x},{z}',e)
            if mask:
                self.coverage['chunks'][f'{dim}/{kind}/{rx}/{rz}']=format(mask,'x')
        except ERRORS as e:
            issue('文件',e)


def scan(world, progress=None, *, context=None, collect=False):
    root=Path(world).resolve(strict=True)
    inv=Inventory(collect)
    if not (root/'level.dat').is_file():
        raise ValueError('请选择包含 level.dat 的 Java 版世界文件夹')
    data=dat(root/'level.dat')['Data']
    inv.storage.load(root)
    if context is not None:
        version_name=data.get('Version',{})
        if isinstance(version_name,dict) and isinstance(version_name.get('Name'),str):
            context['game']=version_name['Name'][:80]
        context['seed']=data.get('WorldGenSettings',{}).get('seed')
    version=data.get('DataVersion',0)
    if not isinstance(version,int) or not 2860<=version<=3955:
        inv.warn('level.dat','超出目标格式范围，部分数据可能无法读取')
    def children(folder):
        try:
            if linked(folder):
                inv.warn(folder.name,'跳过目录链接')
                return []
            return sorted(folder.iterdir()) if folder.exists() else []
        except OSError as e:
            inv.warn(folder.name,e)
            return []
    def dimensions(d,parts):
        for p in children(d):
            if linked(p):
                inv.warn(p.name,'跳过链接')
            elif p.is_dir():
                if p.name in ('region','entities','poi','data') and len(parts)>=2:
                    continue
                if len(parts)>=1 and ((p/'region').is_dir() or (p/'entities').is_dir()):
                    yield p,parts[0]+':'+ '/'.join(parts[1:]+[p.name])
                if len(parts)<20:
                    yield from dimensions(p,parts+[p.name])
                else:
                    inv.warn(p.name,'维度目录过深')
    worlds=[(root/k,v) for k,v in DIM.items() if (root/k).exists()]
    worlds.extend(dimensions(root/'dimensions',[]))
    jobs=[]
    for folder,dim in worlds:
        if linked(folder):
            inv.warn(dim,'跳过链接')
            continue
        inv.dimensions[dim]=Counter()
        for kind in ('region','entities'):
            for p in children(folder/kind):
                if p.suffix!='.mca':
                    continue
                m=re.fullmatch(r'r\.(-?\d+)\.(-?\d+)\.mca',p.name)
                if not m or linked(p) or not p.is_file():
                    inv.warn(p.name,'未支持的区域文件')
                    continue
                jobs.append((p,dim,kind,*map(int,m.groups())))
    if not any(j[1:3]==('minecraft:overworld','region') for j in jobs):
        inv.warn('region','没有找到主世界地形文件')
    for i,job in enumerate(jobs):
        if progress:
            progress(i,len(jobs),job[1]+' / '+job[0].name)
        inv.visit(*job)
    players=set()
    def read_player(p,alias):
        uid=p.get('UUID')
        if uid is not None:
            if not isinstance(uid,memoryview) or len(uid)!=16:
                raise ValueError('UUID 格式无效')
            key=bytes(uid)
            if key in players:
                return
            players.add(key)
            alias='P-'+hashlib.sha256(key).hexdigest()[:16]
        inv.player(p,alias)
    if 'Player' in data:
        try:
            read_player(data['Player'],'本地玩家')
        except ERRORS as e:
            inv.warn('本地玩家',e)
    for p in children(root/'playerdata'):
        if p.suffix!='.dat':
            continue
        alias='P-'+hashlib.sha256(p.stem.encode()).hexdigest()[:10]
        try:
            read_player(dat(p),alias)
        except ERRORS as e:
            inv.warn(alias,e)
    if progress:
        progress(len(jobs),len(jobs),'汇总资产')
    inv.storage.finish()
    return dict(storage=dict(inv.storage.counts),samples=inv.samples,entities=inv.entities,version=VERSION,coverage=inv.coverage,dataVersion=version,items=inv.items,blocks=inv.blocks,
                dimensions=inv.dimensions,stats=dict(inv.stats),issues=inv.issues)

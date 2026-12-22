"""Read-only adapters for the 1.21.1 storage fixtures. Never infer inventory from render caches."""
from collections import Counter
import re
from uuid import UUID

from .nbt import ERRORS, dat, linked


def identity(value):
    if isinstance(value,str):
        return UUID(value)
    if isinstance(value,memoryview) and len(value)==16:
        return UUID(bytes=bytes(value))
    raise ValueError('外部库存标识格式异常')


def location(src):
    return f"{src['dimension']} {src['pos'] or src['player']} {src['host']}"


class Storage:
    def __init__(self, inv):
        self.inv=inv
        self.tables={}
        self.used={}
        self.counts=Counter()

    def register(self, kind, value, record):
        key=(kind,identity(value))
        if key in self.tables:
            self.tables[key]=None
            self.inv.warn(kind,'同一库存标识有多个数据记录，未计入')
        else:
            self.tables[key]=record

    def load(self,root):
        folder=root/'data'
        if linked(folder):
            self.inv.warn('data','跳过世界数据目录链接')
            return
        for kind,name in [('rs','refinedstorage_storages.dat'),('bp','sophisticatedbackpacks.dat')]:
            path=folder/name
            try:
                if not path.exists():
                    continue
                data=dat(path)['data']
                rows=data.items() if kind=='rs' else ((None,b) for b in data['backpackContents'])
                for uid,record in rows:
                    try:
                        if kind=='bp':
                            uid=record['uuid']
                            record=record['contents']
                        self.register(kind,uid,record)
                    except ERRORS:
                        self.inv.warn(name,'库存记录不完整，已跳过')
            except ERRORS:
                self.inv.warn(name,'无法读取仓储数据，关联内容可能缺失')

    def finish(self):
        unused=Counter(k[0] for k in self.tables if k not in self.used)
        for kind,n in unused.items():
            label='RS' if kind=='rs' else '精妙背包'
            self.inv.warn(label,f'{n} 份外部记录没有找到可读的载体，可能是历史残留或未支持的位置，未计入')

    def claim(self,kind,value,src,path):
        key=(kind,identity(value))
        where=location(src)+' '+path
        if key in self.used:
            self.inv.warn(where,'重复引用，同一份库存只统计一次。首次位置 '+self.used[key])
            return None
        self.used[key]=where
        record=self.tables.get(key)
        if record is None:
            self.inv.warn(where,'外部库存缺失或有歧义，不能判定为空')
        return record

    def resources(self,entries,src,path,depth,ae=False,buffer=False):
        if not isinstance(entries,list):
            raise ValueError('资源列表格式不支持')
        values=[]
        for index,row in enumerate(entries):
            try:
                resource=row if ae else row['resource']
                if (ae and row.get('#t')!='ae2:i') or (buffer and resource.get('type')!='refinedstorage:item'):
                    raise ValueError('非物品或未知资源')
                name=resource['id' if ae else 'item']
                n=row['#' if ae else 'amount']
                if not isinstance(n,int) or not 0<n<=2**53-1:
                    raise ValueError('异常数量')
                values.append(dict(id=name,count=n,Slot=index,components=resource.get('components',{})))
            except ERRORS:
                self.inv.warn(location(src)+f' {path}[{index}]','非物品、未知格式或数量异常，跳过该资源')
        self.inv.stacks(values,src,path,depth)

    def rs(self,value,src,path,depth):
        data=self.claim('rs',value,src,path)
        if data is None:
            return
        if data.get('type')!='refinedstorage:item':
            self.inv.warn(location(src),'未支持的 RS 资源类型，未折算为物品')
            return
        self.resources(data['resources'],dict(src,storage='refinedstorage'),path,depth)

    def wrapper(self,data,src,path,depth,system):
        if data.get('upgrades'):
            self.inv.warn(location(src),'精妙系列升级栏待核实，未计入升级附件')
        self.inv.stacks(data['inventory']['Items'],dict(src,storage=system),path,depth)

    def backpack(self,components,src,path,depth):
        key=components.get('sophisticatedcore:storage_uuid')
        if key is None:
            self.inv.warn(location(src)+' '+path,'背包没有可核对的外部库存标识')
            return
        data=self.claim('bp',key,src,path)
        if data is not None:
            self.wrapper(data,src,path,depth,'sophisticatedbackpacks')

    def item(self,name,components,src,path,depth):
        if sum(k in components for k in ('ae2:storage_cell_inv','refinedstorage:storage_reference',
                                          'sophisticatedcore:storage_uuid'))>1:
            self.inv.warn(location(src),'物品同时引用多种私有格式，需核实')
        if 'ae2:storage_cell_inv' in components:
            self.resources(components['ae2:storage_cell_inv'],dict(src,storage='ae2'),path,depth,ae=True)
        elif 'refinedstorage:storage_reference' in components:
            self.rs(components['refinedstorage:storage_reference'],src,path,depth)
        elif name.startswith('refinedstorage:') and name.endswith('_storage_disk'):
            self.inv.warn(location(src)+' '+path,'RS 磁盘没有库存标识，可能尚未初始化')
        elif name.startswith('sophisticatedbackpacks:') and name.endswith('backpack'):
            self.backpack(components,src,path,depth)
        elif 'sophisticatedcore:storage_uuid' in components:
            self.inv.warn(location(src),'未支持此类精妙系列外部存储，未合并内容')

    def drive(self,inv,src,prefix):
        values=[]
        for k,v in inv.items():
            if not v:
                continue
            if not re.fullmatch(prefix+r'\d+',k):
                self.inv.warn(location(src),'未知的驱动器槽位')
                continue
            values.append(dict(v,Slot=int(k[len(prefix):])))
        self.inv.stacks(values,src,'inv')

    def block(self,obj,src):
        host=src['host']
        if host.startswith('sophisticatedstorage:') and 'storageWrapper' in obj:
            self.wrapper(obj['storageWrapper']['contents'],src,'storageWrapper.inventory',0,'sophisticatedstorage')
        elif host.startswith('sophisticatedbackpacks:') and 'backpackData' in obj:
            self.backpack(obj['backpackData'].get('components',{}),src,'backpackData',0)
        elif host=='ae2:drive':
            self.drive(obj['inv'],src,'item')
        elif host=='refinedstorage:disk_drive':
            self.drive(obj['inv'],src,'i')
        elif host.startswith('refinedstorage:') and host.endswith('_storage_block') and 'sid' in obj:
            self.rs(obj['sid'],src,'storageBlock',0)
        elif host=='refinedstorage:interface':
            self.resources(list(obj['ei'].values()),dict(src,storage='refinedstorage'),'ei',0,buffer=True)
            if obj.get('upgr'):
                self.inv.warn(location(src),'RS 接口升级栏未核对')
        elif host=='ae2:interface' and set(obj)<=set(('x','y','z','id','proxy','priority','fuzzy_mode','keepPacked')):
            pass
        elif host in ('ae2:creative_energy_cell','refinedstorage:creative_controller'):
            pass
        else:
            return False
        return True

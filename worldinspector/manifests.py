"""Offline metadata reader. No execution, extraction, or network resolution."""
import zlib
import io
import json
import re
import tomllib
import zipfile
from pathlib import Path
from .nbt import linked

FAB='fabric.mod.json'
NEO='META-INF/neoforge.mods.toml'
NEST='META-INF/jarjar/metadata.json'
MB=1024*1024


def modid(v):
    if not isinstance(v,str) or not re.fullmatch('[a-z0-9_.-]{1,160}',v):
        raise ValueError()
    return v


def read_folder(folder,cfg):
    folder=Path(folder)
    if not folder.is_dir() or linked(folder):
        raise ValueError('请选择实际的 mods 文件夹')
    loader=cfg['loader']
    side=cfg.get('side','server')
    mods,notes,ignored=[],[],[]
    remaining=256*MB
    jars=0

    def parse(source,label,root,depth,carrier=False):
        nonlocal remaining,jars
        jars+=1
        if depth>5 or jars>4096:
            notes.append(label+' · 内嵌层数或文件数超限')
            return
        try:
            with zipfile.ZipFile(source) as z:
                def read(key,limit=2*MB):
                    nonlocal remaining
                    info=z.getinfo(key)
                    if info.file_size>min(limit,remaining) or info.compress_type not in (0,8):
                        raise ValueError()
                    remaining-=info.file_size
                    return z.read(info)
                names=z.namelist()
                primary=FAB if loader=='fabric' else NEO
                wrapper=loader=='neoforge' and NEST in names and primary not in names
                if primary not in names and not wrapper:
                    if not depth or FAB in names or NEO in names or 'META-INF/mods.toml' in names:
                        notes.append(label+' · 未识别所选加载器的清单，检查加载器或文件类型')
                    return
                if not wrapper and names.count(primary)!=1:
                    raise ValueError()
                children=[]
                def add(mid,version,aliases=()):
                    if not isinstance(version,str) or re.search(r'[\x00-\x1f]',version) or len(version)>256 or not version:
                        raise ValueError()
                    if not isinstance(aliases,(list,tuple)):
                        raise ValueError()
                    mod=dict(id=modid(mid),version=version,root=root,source=label,
                             nested=bool(depth),carrier=carrier,aliases=sorted({modid(a) for a in aliases}),deps=[])
                    mods.append(mod)
                    if '$' in version:
                        notes.append(label+' · 未解析的版本占位符')
                    return mod['deps']
                start=len(mods)
                if wrapper:
                    children=[j['path'] for j in json.loads(read(NEST))['jars']]
                elif loader=='fabric':
                    raw=read(FAB)
                    try:
                        a=json.loads(raw)
                    except json.JSONDecodeError:
                        # Some generators emit literal line breaks inside descriptions.
                        a=json.loads(raw,strict=False)
                        if not isinstance(a.pop('description',None),str):
                            raise ValueError()
                        def clean(value):
                            if isinstance(value,str):
                                return all(ord(c)>=32 for c in value)
                            if isinstance(value,dict):
                                return all(clean(k) and clean(v) for k,v in value.items())
                            return not isinstance(value,list) or all(map(clean,value))
                        if not clean(a):
                            raise ValueError()
                    env=a.get('environment','*')
                    if env in ('client','server') and env!=side:
                        ignored.append(label)
                        return
                    if env not in ('client','server','*') or a.get('schemaVersion')!=1:
                        raise ValueError()
                    deps=add(a['id'],a['version'],a.get('provides',[]))
                    for role in ('depends','recommends','suggests','breaks','conflicts'):
                        for target,rule in a.get(role,{}).items():
                            deps.append((modid(target),role,rule))
                    children=[j['file'] for j in a.get('jars',[])]
                else:
                    a=tomllib.loads(read(NEO).decode('utf-8-sig'))
                    if not a['mods']:
                        raise ValueError()
                    for m in a['mods']:
                        v=m['version']
                        if v=='$'+'{file.jarVersion}' and 'META-INF/MANIFEST.MF' in names:
                            found=re.search(r'(?im)^Implementation-Version: ([^\r\n]+)',read('META-INF/MANIFEST.MF').decode())
                            if found:
                                v=found[1].strip()
                        deps=add(m['modId'],v)
                        if a.get('modLoader') in ('javafml','lowcodefml'):
                            deps.append(('fml','required',a['loaderVersion']))
                        else:
                            notes.append(label+' · 未支持的语言加载器')
                        for d in a.get('dependencies',{}).get(m['modId'],[]):
                            scope=d.get('side','BOTH').lower()
                            if scope not in ('both','server','client'):
                                raise ValueError()
                            if scope in ('both',side):
                                role=d.get('type','required').lower()
                                if role not in ('required','optional','incompatible','discouraged'):
                                    raise ValueError()
                                deps.append((modid(d['modId']),role,d.get('versionRange','*')))
                    if NEST in names:
                        children=[j['path'] for j in json.loads(read(NEST))['jars']]
                for key in dict.fromkeys(children):
                    if not isinstance(key,str) or not key.endswith('.jar') or len(key)>512:
                        raise ValueError()
                    if key not in names:
                        notes.append(label+' · 清单指定的内嵌文件不存在')
                        continue
                    parse(io.BytesIO(read(key,32*MB)),label+' › '+key.rsplit('/',1)[-1],root,depth+1,wrapper and (not depth or carrier))
                if wrapper and len(mods)==start and not depth:
                    notes.append(label+' · JarJar 外层未找到可识别模组')
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,RuntimeError,
                OSError,EOFError,zlib.error,zipfile.BadZipFile,OverflowError):
            notes.append(label+' · 清单损坏、超限或格式不受支持，结果可能不完整')

    paths=sorted(p for p in folder.iterdir() if p.suffix.lower()=='.jar' and not p.name.startswith('.'))
    if not paths:
        notes.append('未找到顶层 JAR，请核对 mods 目录')
    for path in paths:
        if linked(path) or not path.is_file():
            notes.append(path.name+' · 跳过链接或非文件')
            continue
        parse(path,path.name,path.name,0)
    return mods,notes,ignored

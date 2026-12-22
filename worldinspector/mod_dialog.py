"""Dependency scan options, imported only by the desktop interface."""


def pack_settings(path):
    """Read settings only. Never follow URLs or extract overrides."""
    import json
    import re
    import zipfile
    with zipfile.ZipFile(path) as z:
        key='modrinth.index.json'
        if z.namelist().count(key)!=1 or z.getinfo(key).file_size>8*1024*1024:
            raise ValueError()
        data=json.loads(z.read(key))
    deps=data['dependencies']
    if data['game']!='minecraft' or data['formatVersion']!=1 or not isinstance(deps,dict):
        raise ValueError()
    loaders=set(deps)&{'fabric-loader','neoforge','forge','quilt-loader'}
    if loaders not in ({'fabric-loader'},{'neoforge'}):
        raise ValueError()
    key=loaders.pop()
    for v in (deps['minecraft'],deps[key]):
        if not isinstance(v,str) or not re.fullmatch(r'[a-zA-Z0-9._+-]{1,96}',v):
            raise ValueError()
    return ('Fabric' if key=='fabric-loader' else 'NeoForge',deps['minecraft'],deps[key])


def options(root,full=False,lang='zh'):
    from .locales import translate
    def t(value): return translate(value, lang)
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    win=tk.Toplevel(root)
    win.title(t('整合包升级体检') if full else t('模组依赖与升级检查'))
    win.transient(root)
    form=ttk.Frame(win,padding=16)
    form.pack(fill='both',expand=True)
    form.columnconfigure(1,weight=1)
    form.columnconfigure(2,weight=1)
    def text(row,col,label,width=1):
        ttk.Label(form,text=label).grid(row=row,column=col,columnspan=width,sticky='w',padx=4,pady=5)
    def field(row,col,width=1,values=None):
        v=tk.StringVar(win)
        if values:
            widget=ttk.Combobox(form,textvariable=v,values=values,state='readonly',width=17)
            v.set(values[0])
        else:
            widget=ttk.Entry(form,textvariable=v,width=20)
        widget.grid(row=row,column=col,columnspan=width,sticky='ew',padx=4,pady=4)
        return v
    def folder(row,label):
        text(row,0,label)
        v=field(row,1,2)
        def browse():
            value=filedialog.askdirectory(parent=win,title=label,mustexist=True)
            if value:
                v.set(value)
        ttk.Button(form,text=t('选择…'),command=browse).grid(row=row,column=3)
        return v
    text(0,0,t('选择原包和前档，再填升级方案。后档留空时只做升级前检查。') if full else t('只读检查 JAR 清单。先选原 mods 文件夹，单包检查无需填写升级项。'),4)
    old=folder(1,t('原 mods 目录'))
    new=folder(2,t('新版 mods（可选）'))
    world=folder(3,t('前档（必选）') if full else t('原世界副本（可选）'))
    text(4,0,t('模拟移除 ID'))
    remove=field(4,1,3)
    text(5,0,t('移除用英文逗号分隔，与新版目录二选一。世界用于核对移除或变版的 ID。'),4)
    text(6,0,t('加载器 / 运行端'))
    loader=field(6,1,values=['Fabric','NeoForge'])
    side=field(6,2,values=[t('服务端'),t('客户端')])
    text(7,1,t('当前版本（可留空）'))
    text(7,2,t('目标版本（留空沿用）'))
    keys=['mc','platform','java','fml']
    params={}
    for i,(key,label) in enumerate(zip(keys,['Minecraft',t('加载器版本'),t('Java 主版本'),t('FML（仅 Neo）')]),8):
        text(i,0,label)
        params[key]=(field(i,1),field(i,2))
    def import_pack(i):
        path=filedialog.askopenfilename(parent=win,title=t('读取版本 · 仍需选择已安装的 mods 目录'),
                                        filetypes=[('Modrinth','*.mrpack')])
        if not path:
            return
        try:
            kind,mc,platform=pack_settings(path)
        except Exception:
            messagebox.showwarning(t('无法读取'),t('请检查包格式，仅支持 Fabric 或 NeoForge。也可手填版本。'),parent=win)
            return
        if kind!=loader.get() and (i or params['platform'][1].get()):
            messagebox.showwarning(t('加载器不同'),t('请先选择原包加载器，前后须相同。'),parent=win)
            return
        loader.set(kind)
        params['mc'][i].set(mc)
        params['platform'][i].set(platform)
        params['fml'][i].set('')
    for i,title in enumerate([t('读取原包版本'),t('读取新版版本')]):
        ttk.Button(form,text=title+' .mrpack',command=lambda i=i:import_pack(i)).grid(row=12,column=i+1)
    text(17,0,t('只读取游戏和加载器版本。玩家请选客户端，Java 和 FML 需另填。'),4)
    if full:
        post=folder(13,t('后档（可选）'))
        text(14,0,t('补充命名空间'))
        watch=field(14,1,3)
        text(15,0,t('可填写 ae2,refinedstorage 等。前后档请使用同一个世界的不同副本。'),4)
    result={}
    def submit():
        if not old.get().strip() or (new.get().strip() and remove.get().strip()):
            messagebox.showwarning(t('核对输入'),t('请选原 mods 目录。新版目录与模拟移除不能同时填写。'),parent=win)
            return
        def fields(i):
            return {key:v[i].get().strip() for key,v in params.items() if v[i].get().strip()}
        cfg=dict(loader=loader.get().lower(),side='server' if side.get()==t('服务端') else 'client',**fields(0))
        if full:
            if not world.get().strip() or not any([post.get().strip(),new.get().strip(),remove.get().strip(),
                                                   fields(1),watch.get().strip()]):
                messagebox.showwarning(t('输入不完整'),t('请选择前档，并填写升级方案、补充命名空间或选择后档。'),parent=win)
                return
            result.update(post=post.get().strip() or None,watch=watch.get().split(',') if watch.get().strip() else [])
        result.update(folder=old.get().strip(),cfg=cfg,target=new.get().strip() or None,
                      world=world.get().strip() or None,next_cfg=fields(1),
                      exclude=[x.strip() for x in remove.get().split(',') if x.strip()])
        win.destroy()
    ttk.Button(form,text=t('生成体检报告') if full else t('开始检查'),command=submit).grid(row=16,column=0,columnspan=4,sticky='ew',pady=6)
    win.grab_set()
    root.wait_window(win)
    return result

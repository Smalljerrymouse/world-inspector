"""Offline desktop and batch entry points."""
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import mkdtemp
import webbrowser

from .core import VERSION, scan
from .diff import inspect_pair
from .mods import inspect_mods
from .checkup import checkup
from .preview import candidates, parse_targets, preview


def save(world, output, result, other=None):
    root=Path(world).resolve(strict=True)
    base=Path(output).resolve()
    if (base.is_relative_to(root) or (other and base.is_relative_to(Path(other).resolve(strict=True)))
            or any((p/'level.dat').exists() for p in [base,*base.parents])):
        raise ValueError('报告目录必须在存档外')
    base.mkdir(parents=True,exist_ok=True)
    folder=Path(mkdtemp(prefix=datetime.now().strftime('WI-%Y%m%d-%H%M%S-'),dir=base))
    template=Path(__file__).with_name('report.html').read_text(encoding='utf8')
    titles={'mods':('依赖与升级检查','MOD COMPATIBILITY'),
            'preview':('模组卸载风险预演','UNINSTALL PREVIEW'),
            'comparison':('世界资产对比','SNAPSHOT COMPARISON'),
            'checkup':('整合包升级体检','UPGRADE CHECKUP')}
    def write(data,page,export=False):
        mode=data.get('mode','inventory')
        body=template
        if mode in titles:
            title,subtitle=titles[mode]
            fragment=Path(__file__).with_name(mode+'.html').read_text(encoding='utf8')
            body=template.split('<!-- VIEW -->')[0]+fragment
            body=body.replace('世界资产清单',title).replace('WORLD INVENTORY',subtitle)
        payload=json.dumps(data,allow_nan=False,ensure_ascii=True,separators=(',',':'))
        if export:
            (folder/(mode+'.json')).write_text(payload,encoding='utf8')
        page.write_text(body.replace('@@DATA@@',payload.replace('<',r'\u003c')),encoding='utf8')
    if result.get('mode')=='checkup':
        for key in ('package','plan','diff'):
            data=result[key]
            if data and (key!='plan' or data['targets']):
                write(data,folder/(key+'.html'))
    html=folder/'report.html'
    write(result,html,True)
    return html


def select_mods(root, options):
    import tkinter as tk
    from tkinter import ttk, messagebox
    dialog=tk.Toplevel(root)
    dialog.title('选择预演对象')
    dialog.transient(root)
    body=ttk.Frame(dialog,padding=18)
    body.pack(fill='both',expand=True)
    ttk.Label(body,text='选择准备移除的命名空间，可多选',font=('Microsoft YaHei UI',12,'bold')).pack(anchor='w')
    ttk.Label(body,text='根据存档中的 ID 列出候选项。请核对它们与模组的对应关系。\n只生成风险清单，不删除模组或修改世界。').pack(anchor='w',pady=6)
    pane=ttk.Frame(body)
    pane.pack(fill='both',expand=True)
    box=tk.Listbox(pane,selectmode='multiple',exportselection=False,height=min(10,max(2,len(options))),
                   font=('Consolas',12),selectbackground='#146653',activestyle='none')
    bar=ttk.Scrollbar(pane,command=box.yview)
    box.configure(yscrollcommand=bar.set)
    bar.pack(side='right',fill='y')
    box.pack(side='left',fill='both',expand=True)
    for name in options:
        box.insert('end',name)
    ttk.Label(body,text='也可手动补充命名空间，用英文逗号分隔' if options else '没有识别到模组 ID，请核对存档或手动填写命名空间').pack(anchor='w',pady=6)
    extra=ttk.Entry(body)
    extra.pack(fill='x')
    result=[]
    def accept():
        values=[options[i] for i in box.curselection()]
        if extra.get().strip():
            values.append(extra.get())
        try:
            result.extend(parse_targets(','.join(values)))
        except ValueError as e:
            messagebox.showwarning('请选择预演对象',str(e),parent=dialog)
            return
        dialog.destroy()
    ttk.Button(body,text='生成风险清单',command=accept).pack(fill='x',pady=7)
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    dialog.grab_set()
    root.wait_window(dialog)
    return result


def desktop(base):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from queue import Queue, Empty
    from threading import Thread
    root=tk.Tk()
    icon=Path(__file__).with_name('icon.png')
    if icon.exists():
        root.iconphoto(True,tk.PhotoImage(file=str(icon)))
    root.title('World Inspector   ·   '+VERSION)
    root.configure(bg='#123c36',padx=34,pady=30)
    root.resizable(False,False)
    def label(s,size,color='#f8faf3',bold=False):
        v=tk.Label(root,text=s,fg=color,bg='#123c36',font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),anchor='w')
        v.pack(fill='x',pady=4)
        return v
    label('WORLD  INSPECTOR     /     JAVA EDITION',10,'#9fe2bb',True)
    label('离线世界资产检查',21,bold=True)
    label('查模组选 mods 目录。查世界请先退出或停服，使用存档副本。\n仅在本机读取，不会加载模组或改写世界。',11)
    state=label('准备就绪',10,'#f2cd83')
    bar=ttk.Progressbar(root,length=490)
    bar.pack(fill='x',pady=8)
    q=Queue()
    def enable():
        for widget in (button,pair,risk,check,health):
            widget.configure(state='normal')
    def check_packages(full=False):
        from .mod_dialog import options
        task=options(root,full)
        if not task:
            return
        for widget in (button,pair,risk,check,health,view):
            widget.configure(state='disabled')
        state.configure(text='正在核对模组清单与版本范围…')
        bar.configure(value=0)
        def worker():
            try:
                report=(checkup(**task,progress=lambda *x:q.put(('step',x))) if full
                        else inspect_mods(**task))
                results=save(task['folder'],base,report,task['target'])
                q.put(('done',(results,report['stats']['warnings']+report['stats']['errors'])))
            except Exception as e:
                q.put(('error',str(e)))
        Thread(target=worker,daemon=True).start()
        tick()
    def run(world,other,planning=False,snapshot=None,targets=None):
        try:
            def step(*x):
                q.put(('step',x))
            if planning:
                snapshot=scan(world,step,collect=True)
                q.put(('select',(world,snapshot,candidates(snapshot))))
                return
            if snapshot is not None:
                result=preview(snapshot,targets)
            else:
                result=inspect_pair(world,other,step) if other else scan(world,step)
            q.put(('done',(save(world,base,result,other),result['stats']['warnings'])))
        except Exception as e:
            q.put(('error',str(e)))
    def tick():
        try:
            while True:
                op,v=q.get_nowait()
                if op=='step':
                    i,n,msg=v
                    bar.configure(maximum=max(n,1),value=i)
                    state.configure(text=f'{i}/{n}  '+msg[:42])
                elif op=='select':
                    world,snapshot,options=v
                    state.configure(text='请选择准备预演的模组')
                    targets=select_mods(root,options)
                    if not targets:
                        enable()
                        state.configure(text='已取消预演')
                        return
                    state.configure(text='正在生成风险清单…')
                    Thread(target=run,args=(world,None,False,snapshot,targets),daemon=True).start()
                else:
                    enable()
                    if op=='error':
                        state.configure(text='扫描未完成')
                        messagebox.showerror('请检查所选目录',v)
                    else:
                        report,n=v
                        bar.configure(maximum=1,value=1)
                        state.configure(text=f'已保存   ·   {n} 项异常或提醒，请查看报告')
                        view.configure(state='normal',command=lambda:webbrowser.open(report.as_uri()))
                        webbrowser.open(report.as_uri())
                    return
        except Empty:
            root.after(75,tick)
    def choose(double=False,planning=False):
        world=filedialog.askdirectory(title='1/2 选择前档 · 较早的备份' if double else '选择世界副本根目录',mustexist=True)
        other=None
        if double and world:
            other=filedialog.askdirectory(title='2/2 选择后档 · 变更后的副本',mustexist=True)
            if not other or not messagebox.askokcancel('确认对比方向',f'前档（较早）\n{world}\n\n后档（较新）\n{other}\n\n差值按后档减前档计算。请确认来自同一个世界。'):
                return
        if world:
            button.configure(state='disabled')
            pair.configure(state='disabled')
            risk.configure(state='disabled')
            check.configure(state='disabled')
            health.configure(state='disabled')
            view.configure(state='disabled')
            state.configure(text='正在读取世界信息…')
            Thread(target=run,args=(world,other,planning),daemon=True).start()
            tick()
    health=tk.Button(root,text='整合包升级体检   /   Upgrade checkup',command=lambda:check_packages(True),bg='#afe7c3',fg='#153b33',
                     font=('Microsoft YaHei UI',12,'bold'),relief='flat',pady=8)
    health.pack(fill='x',pady=(8,0))
    check=tk.Button(root,text='模组依赖与升级检查   /   Mod dependencies',command=check_packages,bg='#e4ece7',fg='#153b33',
                    font=('Microsoft YaHei UI',12,'bold'),relief='flat',pady=9)
    check.pack(fill='x',pady=(10,0))
    risk=tk.Button(root,text='模组卸载风险预演   /   Removal preview',command=lambda:choose(planning=True),bg='#e4ece7',fg='#153b33',
                   font=('Microsoft YaHei UI',12,'bold'),relief='flat',pady=7)
    risk.pack(fill='x',pady=(8,0))
    pair=tk.Button(root,text='对比两份世界存档   /   Compare saves',command=lambda:choose(True),bg='#e4ece7',fg='#153b33',
                   font=('Microsoft YaHei UI',12,'bold'),relief='flat',pady=7)
    pair.pack(fill='x',pady=(8,0))
    button=tk.Button(root,text='扫描单份世界存档 · 含特殊仓储   /   Inventory & storage',command=choose,bg='#e4ece7',fg='#153b33',
                     font=('Microsoft YaHei UI',12,'bold'),relief='flat',pady=7)
    button.pack(fill='x',pady=9)
    view=ttk.Button(root,text='重新打开本次报告',state='disabled')
    view.pack(fill='x')
    label('报告保存在用户主目录下的 WorldInspector-Reports',9,'#bdd3cb')
    root.mainloop()


def main():
    base=Path.home()/'WorldInspector-Reports'
    if len(sys.argv)==1:
        desktop(base)
        return 0
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('world')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--mods',choices=['fabric','neoforge'],help='位置参数改为 mods 文件夹')
    parser.add_argument('--checkup',action='store_true',help='结合原世界检查升级方案')
    parser.add_argument('--post-world',help='复查时指定后档')
    parser.add_argument('--watch',help='补充关注的命名空间，用逗号分隔')
    parser.add_argument('--side',choices=['server','client'])
    plans=parser.add_mutually_exclusive_group()
    plans.add_argument('--target')
    plans.add_argument('--exclude')
    parser.add_argument('--world',dest='asset_world')
    keys=['mc','platform','java','fml']
    for key in keys:
        parser.add_argument('--'+key)
        parser.add_argument('--next-'+key)
    mode.add_argument('--preview',help='只读预演，指定一个或多个命名空间，英文逗号分隔')
    mode.add_argument('--after',help='后档目录，指定时对比两份世界存档')
    parser.add_argument('--out',type=Path,default=base)
    parser.add_argument('--no-open',action='store_true')
    args=parser.parse_args()
    try:
        current={k:getattr(args,k) for k in keys if getattr(args,k)}
        future={k:getattr(args,'next_'+k) for k in keys if getattr(args,'next_'+k)}
        if (args.post_world or args.watch) and not args.checkup:
            parser.error('--post-world 和 --watch 需要 --checkup')
        if not args.mods and any((args.checkup,args.target,args.exclude,args.asset_world,args.side,current,future)):
            parser.error('模组配置需要 --mods')
        if args.mods:
            cfg=dict(loader=args.mods,side=args.side or 'server',**current)
            task=dict(folder=args.world,cfg=cfg,target=args.target,world=args.asset_world,next_cfg=future,
                      exclude=[x.strip() for x in args.exclude.split(',')] if args.exclude else [])
            if args.checkup:
                result=checkup(**task,post=args.post_world,watch=parse_targets(args.watch) if args.watch else [])
            else:
                result=inspect_mods(**task)
        elif args.preview is not None:
            targets=parse_targets(args.preview)
            result=preview(scan(args.world,collect=True),targets)
        else:
            result=inspect_pair(args.world,args.after) if args.after else scan(args.world)
        report=save(args.world,args.out,result,args.after or args.target)
        if sys.stdout:
            print(report, result['stats'])
        if not args.no_open:
            webbrowser.open(report.as_uri())
        if result['stats'].get('errors'):
            return 4
        return 3 if result['stats']['warnings'] else 0
    except Exception as exc:
        if sys.stderr:
            print(str(exc),file=sys.stderr)
        elif not args.no_open:
            from tkinter import messagebox
            messagebox.showerror('检查失败',str(exc))
        return 1

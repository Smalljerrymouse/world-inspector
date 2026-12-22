"""Build static demo reports only from a fictional warehouse."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_mods import jar, FAB
from worldinspector.app import save
from worldinspector.checkup import checkup
from worldinspector.core import VERSION


def snapshot(stage):
    host = 'grove:vault' if stage == 'before' else 'minecraft:chest'
    dimension = 'minecraft:overworld'
    items = []
    for index, (name, count) in enumerate([('diamond',16), ('iron_ingot',48), ('emerald',8)]):
        if index < 2 and stage == 'unsafe':
            continue
        x = 20 if index == 2 else 8 if stage == 'before' else 12
        items.append(dict(item='minecraft:'+name, count=count, kind='block', dimension=dimension,
                          host='minecraft:barrel' if index==2 else host, player='', pos=[x,64,8],
                          path='Items['+str(index)+']'))
    blocks = {'minecraft:barrel':1, host:1} if stage != 'unsafe' else {'minecraft:barrel':1}
    return dict(version=VERSION, items=items, dimensions={dimension:blocks}, blocks=blocks,
                stats=dict(warnings=0, files=1, chunks=1, players=0, entity_chunks=0, empty_entities=0),
                issues=[], storage={}, dataVersion=3955, coverage=dict(players=[], chunks={'demo':'1'}),
                samples={dimension:{host:[[8 if stage=='before' else 12,64,8]]}})


def scenarios():
    def read(path, progress, context, collect):
        context.update(seed=1, game='1.21.1')
        return snapshot(path.name)
    with TemporaryDirectory() as tmp, patch('worldinspector.checkup.scan', read):
        base=Path(tmp)
        for sub in ('mods','before','unsafe','safe'):
            (base/sub).mkdir()
        jar(base/'mods','grove')
        jar(base/'mods','orchard')
        return {stage:checkup(base/'mods',dict(FAB,side='client'),world=base/'before',
                              post=base/stage,exclude=['grove']) for stage in ('unsafe','safe')}


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    for f in ['index.html','island.svg']:
        shutil.copyfile(ROOT/'site'/f,out/f)
    shutil.copyfile(ROOT/'docs/icon.svg',out/'icon.svg')
    (out/'.nojekyll').touch()
    with TemporaryDirectory() as tmp:
        base=Path(tmp)
        (base/'input').mkdir()
        for key, result in {**scenarios(),'inventory':snapshot('before')}.items():
            folder=save(base/'input',base/'out',result,lang='en').parent
            (out/key).mkdir(exist_ok=True)
            for html in folder.glob('*.html'):
                text=html.read_text(encoding='utf8')
                # Mark every linked detail page as synthetic.
                text=text.replace('window.wiMode=mode;', 'window.wiDemo=true;window.wiMode=mode;')
                text=text.replace('● Offline report','Demo · fictional').replace('● 本地离线报告','演示 · 虚构世界')
                text=text.replace('World Inspector v0.6.2', 'World Inspector v0.6.2 (demo)')
                (out/key/html.name).write_text(text,encoding='utf8')


if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'dist/site')

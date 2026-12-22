import os,json,unittest,zipfile,io
from tempfile import TemporaryDirectory
from pathlib import Path
from worldinspector.mods import inspect_mods
from worldinspector.versions import matches

FAB=dict(loader='fabric',mc='1.21.1',platform='0.20.1',java='21')
NEO=dict(loader='neoforge',mc='1.21.1',platform='21.1.264',java='21',fml='4.0.45')

def jar(folder,name,**meta):
    with zipfile.ZipFile(folder/(name+'.jar'),'w') as z:
        z.writestr('fabric.mod.json',json.dumps(dict(dict(schemaVersion=1,id=name,version='1.0'),**meta)))

def neo(folder,name,extra=''):
    with zipfile.ZipFile(folder/(name+'.jar'),'w') as z:
        z.writestr('META-INF/neoforge.mods.toml',f'''modLoader="javafml"
loaderVersion="[4,)"
[[mods]]
modId="{name}"
version="1.0"
'''+extra)

class Mods(unittest.TestCase):
    def test_ranges(self):
        for v,q,ok in [('1.21.1','>=1.21- <1.21.2-',True),('1.21.2-pre1','<1.21.2-',False),
                       ('2.0','^1.2',False),('1.3','~1.2',False),('1.2.3','1.2.x',True),
                       ('3.1',['1.x','>=3'],True),('2.1','>=1 || <2',None),('custom','>=1',None)]:
            self.assertIs(matches('fabric',v,q),ok,q)
        for v,q,ok in [('21.1.264','[21.0.0-beta,)',True),('1.21','[1.21.1]',False),
                       ('1.2','(,1.2]',True),('2','[1,2)',False),('2','[1,2]',True),
                       ('1.0','[1.0.0]',True),('2','1.0',None)]:
            self.assertIs(matches('neoforge',v,q),ok,q)

    def test_graph(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            jar(d,'lib',provides=['alias'])
            jar(d,'api',depends={'alias':'*'},recommends={'extra':'*'})
            jar(d,'base',depends={'api':'*'},suggests={'demo':'*'})
            jar(d,'client',environment='client',depends={'absent':'*'})
            r=inspect_mods(d,FAB,exclude=['lib'])
            self.assertEqual(r['before']['errors'],0)
            self.assertEqual(r['stats']['errors'],1)
            self.assertEqual(r['affected'],['api','base'])
            self.assertEqual(r['paths']['base'],['base','api','alias'])
            self.assertEqual(r['stats']['newErrors'],1)
            self.assertNotIn('client',[m['id'] for m in r['mods']])
            self.assertEqual(next(e for e in r['edges'] if e['target']=='demo')['level'],'optional')

    def test_nested_and_cycle(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            inner=io.BytesIO()
            with zipfile.ZipFile(inner,'w') as child:
                child.writestr('fabric.mod.json',json.dumps(dict(schemaVersion=1,id='nested',version='2')))
            with zipfile.ZipFile(d/'bundle.jar','w') as z:
                z.writestr('fabric.mod.json',json.dumps(dict(schemaVersion=1,id='bundle',version='1',jars=[dict(file='lib.jar')])))
                z.writestr('lib.jar',inner.getvalue())
            jar(d,'left',depends={'nested':'*','right':'*'})
            jar(d,'right',depends={'left':'*'})
            r=inspect_mods(d,FAB,exclude=['bundle'])
            self.assertEqual(r['affected'],['left','right'])
            self.assertEqual(r['paths']['right'],['right','left','nested'])
            self.assertEqual(r['before']['errors'],0)

    def test_platform(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            jar(d,'app',depends={'minecraft':'1.21.1','fabricloader':'>=0.19'})
            result=inspect_mods(d,FAB,next_cfg={'mc':'1.21.2'})
            self.assertEqual(result['stats']['newErrors'],1)
            self.assertEqual(result['affected'],['app'])

    def test_upgrade(self):
        with TemporaryDirectory() as tmp:
            a=Path(tmp);b=a/'new';b.mkdir()
            jar(a,'lib');jar(b,'lib',version='2.0')
            jar(a,'mod',depends={'lib':'>=1'})
            jar(b,'mod',version='1.1',depends={'lib':'<2'},breaks={'lib':'>=2'})
            r=inspect_mods(a,FAB,target=b)
            self.assertEqual(r['stats']['newErrors'],2)
            self.assertEqual(len(r['changes']),2)
            self.assertTrue(r['rules'])
            self.assertEqual(inspect_mods(b,FAB,target=a)['stats']['resolved'],2)

    def test_neo_optional_side(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            neo(d,'mod','''[[dependencies.mod]]
modId="lib"
type="optional"
versionRange="[2,)"
[[dependencies.mod]]
modId="gui"
side="CLIENT"
''')
            self.assertEqual(inspect_mods(d,NEO)['stats']['errors'],0)
            neo(d,'lib')
            self.assertEqual(inspect_mods(d,NEO)['stats']['errors'],1)
            self.assertEqual(inspect_mods(d,dict(NEO,side='client'))['stats']['errors'],2)

    def test_ambiguous(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            jar(d,'one');jar(d,'two',id='one')
            (d/'x.jar').write_bytes(b'broken')
            neo(d,'other')
            jar(d,'goal',depends={'one':'>=2','minecraft':'>=1'})
            r=inspect_mods(d,dict(loader='fabric'))
            self.assertGreaterEqual(r['stats']['warnings'],4)
            self.assertEqual(r['stats']['errors'],1)

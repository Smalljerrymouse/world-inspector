"""Minimal synthetic reproductions from public pack testing."""
import io
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.test_mods import jar, neo, FAB, NEO
from worldinspector.mods import inspect_mods


class PublicPacks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)

    def test_description_newline_preserves_dependencies(self):
        with zipfile.ZipFile(self.d/'app.jar','w') as z:
            z.writestr('fabric.mod.json','{"schemaVersion":1,"id":"app","version":"1",'
                       '"description":"a\nb","depends":{"lost":"*"}}')
        self.assertEqual(inspect_mods(self.d,FAB)['affected'],['app'])

    def test_jarjar_carrier(self):
        neo(self.d,'inside')
        inner=(self.d/'inside.jar').read_bytes()
        with zipfile.ZipFile(self.d/'inside.jar','w') as z:
            z.writestr('META-INF/jarjar/metadata.json','{"jars":[{"path":"inner.jar"}]}')
            z.writestr('inner.jar',inner)
        neo(self.d,'addon','[[dependencies.addon]]\nmodId="inside"')
        r=inspect_mods(self.d,NEO)
        self.assertEqual(r['stats']['errors'],0)
        self.assertEqual(len(r['mods']),2)
        self.assertTrue(inspect_mods(self.d,NEO,exclude=['inside'])['affected'])

    def test_version_matrix_guard(self):
        neo(self.d,'addon','[[dependencies.addon]]\nmodId="minecraft"\nversionRange="[1.21,1.21.1)"')
        for cfg,errors in [(NEO,0),(dict(NEO,mc='1.21.2'),1),(dict(NEO,fml='4.0.39'),0)]:
            self.assertEqual(inspect_mods(self.d,cfg)['stats']['errors'],errors)

    def test_runtime_dependency(self):
        jar(self.d,'app',depends={'mixinextras':'>=0.3.2'})
        self.assertEqual(inspect_mods(self.d,FAB)['stats']['errors'],0)
        self.assertEqual(inspect_mods(self.d,dict(FAB,platform='0.20.1'))['edges'][0]['actual'],'0.5.5')
        self.assertEqual(inspect_mods(self.d,dict(FAB,platform='0.14.0'))['stats']['errors'],1)

    def bundle(self,name,version,requires=None):
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as inner:
            inner.writestr('fabric.mod.json',json.dumps(dict(schemaVersion=1,id='lib',version=version,
                                                            depends=requires or {})))
        jar(self.d,name,jars=[dict(file='inner.jar')])
        with zipfile.ZipFile(self.d/(name+'.jar'),'a') as z:
            z.writestr('inner.jar',data.getvalue())

    def test_candidates(self):
        self.bundle('first','1')
        self.bundle('second','2')
        jar(self.d,'consumer',depends={'lib':'>=1'})
        self.assertEqual(inspect_mods(self.d,FAB)['stats']['warnings'],0)
        jar(self.d,'consumer',depends={'lib':'>=2'})
        self.assertGreater(inspect_mods(self.d,FAB)['stats']['warnings'],0)
        jar(self.d,'consumer',depends={'lib':'>=3'})
        self.assertEqual(inspect_mods(self.d,FAB)['stats']['errors'],1)

    def test_unrequired_nested(self):
        self.bundle('first','1',{'java':'>=25'})
        self.assertEqual(inspect_mods(self.d,FAB)['edges'][0]['level'],'review')
        jar(self.d,'app',depends={'lib':'*'})
        self.assertEqual(inspect_mods(self.d,FAB)['stats']['errors'],1)


    def test_import_settings_only(self):
        from worldinspector.mod_dialog import pack_settings
        f=self.d/'test.mrpack'
        for deps,works in [({'fabric-loader':'0.19.3'},True),
                           ({'fabric-loader':'1','neoforge':'2'},False),
                           ({'forge':'52'},False)]:
            with zipfile.ZipFile(f,'w') as z:
                z.writestr('modrinth.index.json',json.dumps(dict(game='minecraft',formatVersion=1,
                           dependencies=dict(minecraft='1.21.1',**deps))))
                z.writestr('overrides/test.txt','never extract')
            if works:
                self.assertEqual(pack_settings(f),('Fabric','1.21.1','0.19.3'))
            else:
                with self.assertRaises(ValueError):
                    pack_settings(f)
        self.assertEqual(list(self.d.iterdir()),[f])

import csv
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from worldinspector.core import scan
from worldinspector.diff import compare, inspect_pair


def stack(x,n,slot=0,dim='a:b',path='Items'):
    return dict(kind='block',dimension=dim,pos=[x,0,0],host='m:box',player='',
                item='a:gem',count=n,path=f'{path}[{slot}]')


def snap(*rows):
    return dict(dataVersion=3955,items=list(rows),dimensions={'a:b':{}},
                stats=dict(warnings=0),issues=[],coverage={'players':[],'chunks':{}})


class Differences(unittest.TestCase):
    def test_slot_change(self):
        self.assertEqual(compare(snap(stack(1,3),stack(1,5,1)),snap(stack(1,8,2)))['items'],[])

    def test_split_and_partial(self):
        d=compare(snap(stack(1,10)),snap(stack(1,2),stack(2,3),stack(3,4)))
        row=d['items'][0]
        self.assertEqual((row['delta'],row['possible'],row['pattern']),(-1,7,'multiple'))
        self.assertEqual([x['delta'] for x in row['locations']],[-8,3,4])
        self.assertEqual(d['stats']['decreased'],1)

    def test_context(self):
        for target in [stack(0,2,dim='a:c'),stack(0,2,path='Items[3] › m:bag')]:
            r=compare(snap(stack(0,2)),snap(target))
            self.assertEqual(r['stats']['possible'],2)
            self.assertEqual(r['items'][0]['pattern'],'single')
        a=snap(stack(0,2,path='Items[3] › m:bag'))
        b=snap(stack(0,2,path='Items[6] › m:bag'))
        self.assertFalse(compare(a,b)['items'])

    def test_uncertain(self):
        for key,v in [('players',['P-other']),('chunks',{'dim/region/1/1':'01'})]:
            a,b=snap(stack(1,2)),snap(stack(2,1))
            a['coverage'][key]=v
            self.assertEqual(compare(a,b)['stats']['possible'],0)
            self.assertTrue(compare(a,b)['stats']['warnings'])
        a=snap(stack(1,2))
        a['stats']['warnings']=1
        self.assertEqual(compare(a,snap(stack(2,2)))['items'][0]['pattern'],'review')

    def test_report_guard(self):
        from worldinspector.app import save
        with TemporaryDirectory() as path:
            a,b = Path(path)/'a',Path(path)/'b'
            a.mkdir()
            b.mkdir()
            result = compare(snap(),snap())
            with self.assertRaises(ValueError):
                save(a,b/'out',result,other=b)
            self.assertFalse((b/'out').exists())
            result['issues']=[dict(location='</script><script>boom',message='test')]
            html=save(a,path,result,other=b)
            self.assertTrue(html.with_name('comparison.json').is_file())
            self.assertNotIn('</script><script>boom',html.read_text(encoding='utf8'))

    def test_same_world(self):
        with TemporaryDirectory() as path:
            with self.assertRaisesRegex(ValueError,'不同'):
                inspect_pair(path,path)

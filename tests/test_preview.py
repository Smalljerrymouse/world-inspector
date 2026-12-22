from collections import Counter
import csv
import os
import unittest
from pathlib import Path
from worldinspector.core import scan, Inventory
from worldinspector.preview import preview, candidates, parse_targets


def snapshot(*rows):
    return dict(items=list(rows), dimensions={'minecraft:overworld':{}},
                stats={'warnings':0}, dataVersion=3955, issues=[])


def stack(item,host='minecraft:chest',**kwargs):
    x=dict(item=item,host=host,count=4,kind='block',path='Items[0]',
           player='',dimension='minecraft:overworld',pos=[0,1,2])
    return dict(x,**kwargs)


class Preview(unittest.TestCase):
    def test_selection(self):
        for value in ('minecraft','player','a:b','*','','a,,b','A'):
            with self.assertRaises(ValueError):
                parse_targets(value)
        self.assertEqual(parse_targets('a, b,a'),['a','b'])
        r=preview(snapshot(stack('abcd:gem')),['abc'])
        self.assertEqual(r['items'],[])
        self.assertEqual(r['stats']['warnings'],1)

    def test_unique(self):
        gold=stack('minecraft:gold','m:box',entity='m:chest')
        a=snapshot(gold,stack('m:gem','m:box'),stack('x:gem',path='Items[2] › m:bag[0]'),
                   stack('mod:gem'),stack('minecraft:egg',entity='m:crate'))
        r=preview(a,['m','x'])
        self.assertEqual((r['stats']['direct'],r['stats']['rescue']),(8,8))
        self.assertEqual(len(r['items']),4)
        self.assertEqual(preview(a,['m'])['stats']['rescue'],12)
        self.assertEqual(preview(a,['x'])['stats']['rescue'],0)

    def test_nested_player(self):
        inv=Inventory()
        inv.player({'Inventory':[{'id':'bags:pouch','components':{'minecraft:container':[
            {'slot':5,'item':{'id':'minecraft:diamond','count':7}}]}}]},'P-one')
        r=preview(snapshot(*inv.items),['bags'])
        self.assertEqual(r['stats']['playersRisk'],1)
        self.assertEqual(r['stats']['rescue'],7)
        self.assertEqual(r['stats']['direct'],1)
        self.assertIn('bags:pouch',r['items'][0]['path'])

    def test_dimension_and_issues(self):
        a=snapshot(stack('minecraft:diamond',dimension='m:sky'))
        a['dimensions']['m:sky']={'minecraft:stone':32,'m:block':2}
        a['stats']['warnings']=1
        a['issues']=[dict(location='chunk',message='damaged')]
        r=preview(a,['m'])
        self.assertEqual(r['stats']['rescue'],4)
        self.assertEqual(r['stats']['targetBlocks'],2)
        self.assertEqual(r['stats']['warnings'],1)
        self.assertEqual(r['dimensionsRisk'],['m:sky'])

    def test_private_storage(self):
        inv=Inventory()
        inv.container(dict(Items=[],ForgeCaps={'m:storage':{}}),dict(host='m:box',pos=[1,2,3],dimension='m:w'))
        self.assertEqual(len(inv.issues),1)
        self.assertFalse(inv.items)

    def test_coordinates_and_entities(self):
        inv=Inventory()
        inv.dimensions['m:w']=Counter()
        inv.terrain(dict(xPos=-1,zPos=1,sections=[dict(Y=-2,block_states={
            'palette':[{'Name':'x:ore'}]})]),'m:w',-1,1)
        inv.entity({'id':'x:cart','Pos':[1,2,3],'Items':[{'id':'minecraft:egg'}]},'m:w')
        a=snapshot(*inv.items)
        a.update(dimensions=inv.dimensions,samples=inv.samples,entities=inv.entities)
        r=preview(a,['x'])
        self.assertEqual(r['blocks'][0]['positions'][0],[-16,-32,16])
        self.assertLessEqual(len(r['blocks'][0]['positions']),8)
        self.assertEqual(r['stats']['targetBlocks'],4096)
        self.assertEqual(r['stats']['targetEntities'],1)
        self.assertEqual(r['stats']['rescue'],1)

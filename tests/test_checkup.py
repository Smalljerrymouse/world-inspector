import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test_mods import FAB,NEO,jar
from tests.test_diff import snap, stack
from worldinspector.checkup import checkup, reconcile


class Checkup(unittest.TestCase):
    def test_movement(self):
        a=snap(stack(1,5),stack(1,8,1),stack(2,6))
        b=snap(stack(1,3),stack(2,16))
        for row in a['items']+b['items']:
            if row['pos'][0]==2:
                row['host']='minecraft:chest'
        result=reconcile(a,b,['m'])
        self.assertEqual(result['tracked'][0]['before'],13)
        self.assertEqual(result['tracked'][0]['after'],3)
        self.assertEqual(result['tracked'][0]['elsewhere'],10)
        self.assertEqual(result['tracked'][0]['destination']['pos'],[2,0,0])
        self.assertEqual(result['remaining']['rescue'],3)
        self.assertEqual(result['diff']['stats']['decreased'],0)

    def test_unexpected_loss(self):
        r=reconcile(snap(stack(0,4)),snap(),[])
        self.assertEqual(r['untracked'],4)
        self.assertEqual(r['diff']['stats']['decreased'],4)
        self.assertFalse(r['tracked'])

    def test_incomplete(self):
        a,b=snap(stack(0,4)),snap(stack(1,4))
        r=reconcile(a,b,['m'],['来源不一致'])
        self.assertIsNone(r['tracked'][0]['elsewhere'])
        self.assertIsNone(r['untracked'])
        self.assertTrue(r['diff']['stats']['warnings'])

    def test_many_sinks(self):
        r=reconcile(snap(stack(0,5)),snap(stack(1,2),stack(2,3)),['m'])
        self.assertEqual(r['diff']['stats']['possible'],5)
        self.assertTrue(all(x['destination'] is None for x in r['tracked']))

    def test_inputs(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                checkup(tmp,FAB,world=None)
            with self.assertRaisesRegex(ValueError,'不同'):
                checkup(tmp,FAB,world=tmp,post=tmp,target=tmp)

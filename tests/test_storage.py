import json
import os
import unittest
from pathlib import Path
from collections import Counter
from worldinspector.core import Inventory, scan
from worldinspector.preview import preview
from worldinspector.diff import compare


def totals(rows):
    result=Counter()
    for row in rows:
        result[row['item']]+=row['count']
    return result


class Storage(unittest.TestCase):
    def test_repeated_reference(self):
        inv=Inventory()
        uid=memoryview(bytes(16))
        inv.storage.register('rs',uid,{'type':'refinedstorage:item','resources':[
            {'amount':300,'resource':{'item':'minecraft:coal'}}]})
        disk={'id':'refinedstorage:1k_storage_disk','components':{'refinedstorage:storage_reference':uid}}
        inv.player({'Inventory':[disk,disk],'EnderItems':[disk]},'P-one')
        self.assertEqual(totals(inv.items),{'minecraft:coal':300,'refinedstorage:1k_storage_disk':3})
        self.assertEqual(len(inv.issues),2)
        self.assertNotIn('00000000-0000',json.dumps(inv.issues))

    def test_unknown_missing_and_orphans(self):
        inv=Inventory()
        inv.storage.register('rs',memoryview(bytes(16)),{'type':'refinedstorage:item','resources':[
            {'amount':23,'resource':{'item':'minecraft:diamond'}}]})
        inv.player({'Inventory':[{'id':'refinedstorage:1k_storage_disk','components':{
            'refinedstorage:storage_reference':memoryview(bytes([1])*16)}}]},'A')
        inv.storage.finish()
        self.assertEqual(len(inv.issues),2)
        self.assertNotIn('minecraft:diamond',totals(inv.items))

    def test_ae_partial(self):
        inv=Inventory()
        inv.player({'Inventory':[{'id':'ae2:item_storage_cell_1k','components':{
            'ae2:storage_cell_inv':[{'#t':'ae2:f','#':100,'id':'minecraft:water'},
                {'#t':'ae2:i','#':-1,'id':'minecraft:iron_ingot'},
                {'#t':'ae2:i','#':200,'id':'minecraft:gold_ingot'}]}}]},'P')
        self.assertEqual(totals(inv.items),{'ae2:item_storage_cell_1k':1,'minecraft:gold_ingot':200})
        self.assertEqual(len(inv.issues),2)


    def test_duplicate_uuid_table(self):
        inv=Inventory()
        uid=memoryview(bytes(16))
        for amount in [10,20]:
            inv.storage.register('bp',uid,{'inventory':{'Items':[{'id':'minecraft:diamond','count':amount}]}})
        inv.player({'Inventory':[{'id':'sophisticatedbackpacks:backpack',
                    'components':{'sophisticatedcore:storage_uuid':uid}}]},'test')
        self.assertNotIn('minecraft:diamond',totals(inv.items))
        self.assertTrue(inv.issues)

    def test_unsupported_component(self):
        inv=Inventory()
        inv.player({'Inventory':[{'id':'ae2:item_storage_cell_1k','components':{
            'ae2:storage_cell_inv':[{'#t':'ae2:i','#':3,'id':'minecraft:diamond'}],
            'minecraft:container':[{'slot':5,'item':{'id':'minecraft:diamond','count':3}}]}}]},'P')
        self.assertEqual(totals(inv.items)['minecraft:diamond'],3)
        self.assertTrue(inv.issues)

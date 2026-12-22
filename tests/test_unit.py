import gzip
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from worldinspector.core import Inventory, section_data, scan
from worldinspector.nbt import region


class Checks(unittest.TestCase):
    def test_region_recovery(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'r.-1.0.mca'
            bad=struct.pack('>IB',1,4)
            ext=struct.pack('>IB',1,129)
            p.write_bytes(struct.pack('>II',513,769).ljust(8192,b'\0')+
                          bad.ljust(4096,b'\0')+ext.ljust(4096,b'\0'))
            p.with_name('c.-31.0.mcc').write_bytes(gzip.compress(b'\x0a\0\0\0'))
            errors=[]
            self.assertEqual(list(region(p,-1,0,lambda x,e:errors.append(x))),[(-31,0,{})])
            self.assertEqual(errors,['-32,0'])
            p.write_bytes(b'a')
            with self.assertRaises(ValueError):
                list(region(p,0,0,print))

    def test_padding(self):
        words=[0]*342
        words[-1]=16<<15
        counts,lookup=section_data(dict(palette=[dict(Name=f'm:a{i}') for i in range(17)],
                                        data=struct.pack('>342Q',*words)))
        self.assertEqual(lookup(4095),'m:a16')
        self.assertEqual(counts,{'m:a0':4095,'m:a16':1})

    def test_slots(self):
        i=Inventory()
        i.player({'Inventory':[{'id':'a:b','Slot':1,'Count':5},{'id':'a:b','Slot':1},
            {'Slot':2,'id':'a:b','count':-2},{'Slot':3,'id':'a:c','tag':{
                'BlockEntityTag':{'Items':[{'id':'m:a','Count':8}]}}}]},'A')
        self.assertEqual([v['count'] for v in i.items],[5,1,8])
        self.assertEqual(len(i.issues),2)

    def test_duplicates(self):
        with TemporaryDirectory() as tmp:
            w=Path(tmp)
            pl=b'\x0b\0\x04UUID\0\0\0\x04'+bytes(16)+b'\x09\0\x09Inventory'+bytes(5)+b'\0'
            root=b'\x0a\0\0'
            (w/'level.dat').write_bytes(gzip.compress(root+b'\x0a\0\x04Data\x0a\0\x06Player'+pl+b'\0\0'))
            (w/'playerdata').mkdir()
            (w/'playerdata/a.dat').write_bytes(gzip.compress(root+pl))
            r=scan(w)
            self.assertEqual(r['stats']['players'],1)
            self.assertGreater(r['stats']['warnings'],0)

    def test_output(self):
        from worldinspector.app import save
        with TemporaryDirectory() as tmp:
            w=Path(tmp)/'world'
            w.mkdir()
            with self.assertRaises(ValueError):
                save(w,w/'out',{})
            self.assertFalse((w/'out').exists())
            a=save(w,tmp,{'attack':'</script><script>boom'})
            self.assertNotIn('</script><script>boom',a.read_text(encoding='utf8'))
            self.assertNotEqual(a,save(w,tmp,{}))

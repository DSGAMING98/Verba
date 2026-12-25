import unittest
from verba.interpreter import run, Interpreter
from verba.runtime import RuntimeFault

class AdvancedCollections(unittest.TestCase):
    def check(self,source,expected):
        out=[]; run(source,output_fn=out.append); self.assertEqual(out,expected)
    def test_tuple(self): self.check('let a as tuple be tuple 1 next 2\nsay item 1 in a\nsay length of a\nsay typeof a',['2','2','tuple'])
    def test_set(self): self.check('let a be set 1 next 1 point 0 next true next 2\nsay a\nsay a contains true',['set {1, true, 2}','true'])
    def test_union(self): self.check('let a be set 1 next 2\nlet b be set 2 next 3\nsay a union b\nsay a intersection b\nsay a difference b',['set {1, 2, 3}','set {2}','set {1}'])
    def test_set_order(self): self.check('let a be set 1 next 2\nlet b be set 2 next 1\nsay a equals b\nsay a same as b',['true','false'])
    def test_range(self): self.check('let a be range 1 through 5 step 2\nfor each x in a\n    say x\nsay item 1 in a\nsay a contains 4',['1','3','5','3','false'])
    def test_reverse(self): self.check('for each x in range 3 through 1 step negative 1\n    say x\nsay length of range 3 through 1',['3','2','1','0'])
    def test_enum(self): self.check('enum Color with Red next Blue\nlet a be item text Red end text in Color\nsay a\nsay a equals item text Red end text in Color\nenum Other with Red\nsay a equals item text Red end text in Other',['Color.Red','true','false'])
    def test_record(self): self.check('let a be record text name end text holds text Ada end text next text age end text holds 19\nsay item text age end text in a\nsay typeof a',['19','record'])
    def test_unpack(self): self.check('unpack a and b in tuple 2 next 3\nsay a plus b',['5'])
    def test_atomic_unpack(self): self.check('let a be 1\nconstant b be 2\ntry\n    unpack a and b in tuple 3 next 4\ncatch\n    say a',['1'])
    def test_structural(self): self.check('let a be list 1 next 2\nlet b be list 1 next 2\nsay a equals b\nsay a same as b',['true','false'])
    def test_map_order(self): self.check('let a be map text x end text holds 1 next text y end text holds 2 end map\nlet b be map text y end text holds 2 next text x end text holds 1 end map\nsay a equals b',['true'])
    def test_cycles(self): self.check('let a be empty list\nlet b be empty list\nappend a to a\nappend b to b\nsay a equals b\nappend 1 to b\nsay a equals b',['true','false'])
    def test_empty(self): self.check('say length of empty tuple\nsay length of empty set\nsay length of empty record',['0','0','0'])
    def test_invalid(self):
        for s in ['say range 1 through 2 step 0','say range 1 through 100001','say range true through 2','say set empty list','let a be tuple 1\nput 2 at 0 in a','let a be empty record\nput 2 at text x end text in a','enum Color with Red next Red','let a be record text x end text holds 1 next text x end text holds 2','unpack a and a in tuple 1 next 2','unpack a and b in tuple 1','say 1 union 2']:
            with self.subTest(s=s),self.assertRaises(RuntimeFault): run(s,output_fn=lambda x:None)

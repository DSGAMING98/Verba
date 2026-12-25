import unittest
from verba.interpreter import run, Interpreter
from verba.runtime import RuntimeFault
from verba.structures import Array, HashTable

class Collections(unittest.TestCase):
    def check(self, source, expected):
        out=[]; engine=run(source,output_fn=out.append); self.assertEqual(out,expected); return engine
    def test_list(self): self.check('say list 1 next true next nothing end list',['[1, true, nothing]'])
    def test_empty(self): self.check('say list end list\nsay map end map',['[]','{}'])
    def test_append(self): self.check('let a be list end list\nappend 3 to a\nsay item 0 in a',['3'])
    def test_put(self): self.check('let a be list 1 end list\nput 4 at 0 in a\nsay a',['[4]'])
    def test_map(self): self.check('let a be map text x end text holds 2 end map\nsay item text x end text in a',['2'])
    def test_map_insert(self): self.check('let a be map end map\nput 4 at text x end text in a\nsay a',['{x: 4}'])
    def test_map_update(self): self.check('let a be map text x end text holds 1 end map\nput 4 at text x end text in a\nsay length of a\nsay a',['1','{x: 4}'])
    def test_duplicate_key(self): self.check('say map text x end text holds 1 next text x end text holds 2 end map',['{x: 2}'])
    def test_nested(self): self.check('let a be list list 9 end list end list\nsay item 0 in item 0 in a',['9'])
    def test_alias(self): self.check('let a be list end list\nlet b be a\nappend 1 to b\nsay a',['[1]'])
    def test_cycle(self): self.check('let a be list end list\nappend a to a\nsay a',['[<cycle>]'])
    def test_length(self): self.check('say length of text abc end text\nsay length of list 1 next 2 end list',['3','2'])
    def test_text_index(self): self.check('say item 1 in text abc end text',['b'])
    def test_foreach(self): self.check('for each x in list 1 next 2 end list\n    say x',['1','2'])
    def test_map_order(self): self.check('for each x in map text b end text holds 1 next text a end text holds 2 end map\n    say x',['b','a'])
    def test_snapshot(self): self.check('let a be list 1 next 2 end list\nfor each x in a\n    append x to a\nsay length of a',['4'])
    def test_loop_signals(self): self.check('for each x in list 1 next 2 next 3 next 4 end list\n    if x equals 2\n        continue\n    if x equals 4\n        break\n    say x',['1','3'])
    def test_raise(self): self.check('try\n    raise text oops end text\ncatch problem\n    say problem',['oops'])
    def test_catch_runtime(self): self.check('try\n    say 1 divided by 0\ncatch problem\n    say problem',['Division or modulo by zero'])
    def test_catch_optional(self): self.check('try\n    say missing\ncatch\n    say 1',['1'])
    def test_return_through_try(self): self.check('define f\n    try\n        return 7\n    catch\n        return 0\nsay call f end call',['7'])
    def test_function_fault(self): self.check('define f\n    raise text bad end text\ntry\n    call f end call\ncatch problem\n    say problem',['bad'])
    def test_custom_storage(self):
        e=self.check('let a be list end list\nlet b be map end map',[])
        self.assertIsInstance(e.environment.bindings['a'],Array); self.assertIsInstance(e.environment.bindings['b'],HashTable)
    def test_invalid(self):
        for s in ['say item 1 in list end list','say item true in list 1 end list','say item negative 1 in list 1 end list','say item 1 in map end map','say item text x end text in map end map','append 1 to missing','let a be 1\nappend 2 to a','let a be list 1 end list\nput 2 at 3 in a','raise 1','say length of 1','for each x in 1\n    say x']:
            with self.subTest(s=s), self.assertRaises(RuntimeFault): run(s,output_fn=lambda x:None)

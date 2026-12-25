import unittest
from verba.interpreter import Interpreter
from verba.runtime import RuntimeFault
class AsyncTests(unittest.TestCase):
    def run_code(self,s):
        out=[]; Interpreter(output_fn=out.append).run(s); return out
    def test_async(self):
        self.assertEqual(self.run_code('let a be atomic 0\nlet w be async text say atomicadd shared with 7 end text with a\nsay await w'),['7'])
    def test_channel(self):
        self.assertEqual(self.run_code('let c be channel 2\nlet w be async text say send shared with 42 end text with c\nsay receive c\nsay await w'),['42','42'])
    def test_fifo(self):
        self.assertEqual(self.run_code('let c be channel 2\nsay send c with 1\nsay send c with 2\nsay receive c\nsay receive c'),['1','2','1','2'])
    def test_parallel(self):
        self.assertEqual(self.run_code('let a be atomic 0\nlet r be parallel list text say atomicadd shared with 1 end text next text say atomicadd shared with 1 end text end list with a\nsay atomicread a'),['2'])
    def test_invalid(self):
        for s in ['say channel 0','say receive 1','let c be channel 1\nsay send c with list 1','let c be channel 1\nsay receive c']:
            with self.subTest(s=s),self.assertRaises(RuntimeFault): self.run_code(s)

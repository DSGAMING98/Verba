import unittest
from verba.interpreter import Interpreter
from verba.runtime import RuntimeFault
from verba.concurrency import Atomic
from threading import Thread
class ConcurrencyTests(unittest.TestCase):
    def run_code(self,s):
        out=[]; Interpreter(output_fn=out.append).run(s); return out
    def test_atomic(self): self.assertEqual(self.run_code('let a be atomic 2\nsay atomicadd a with 3\nsay atomicread a'),['5','5'])
    def test_worker(self): self.assertEqual(self.run_code('let a be atomic 0\nlet w be spawn text say atomicadd shared with 7 end text with a\nsay awaitworker w\nsay atomicread a'),['7','7'])
    def test_lock(self): self.assertEqual(self.run_code('let a be atomic 1\nsynchronized a\n    say atomicadd a with 2'),['3'])
    def test_race(self):
        a=Atomic(0,None)
        def work():
            for _ in range(2000): a.add(1,None)
        threads=[Thread(target=work) for _ in range(8)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(a.read(),16000)
    def test_invalid(self):
        with self.assertRaises(RuntimeFault): self.run_code('let a be atomic true')
    def test_worker_error(self):
        with self.assertRaises(RuntimeFault): self.run_code('let a be atomic 0\nlet w be spawn text say missing end text with a\nsay awaitworker w')

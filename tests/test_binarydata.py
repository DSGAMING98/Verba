import unittest
from verba.interpreter import Interpreter
from verba.runtime import RuntimeFault
class BinaryTests(unittest.TestCase):
    def run_code(self,s):
        out=[]; Interpreter(output_fn=out.append).run(s); return out
    def test_roundtrip(self):
        self.assertEqual(self.run_code('let b be buffer 4\nunsafe\n    let p be pointer b at 0\n    writebinary p with 258 at 2\n    say readbinary p at 2\nsay b\nsay binarylength b'),['258','02010000','4'])
    def test_bounds(self):
        with self.assertRaises(RuntimeFault): self.run_code('let b be buffer 2\nunsafe\n    let p be pointer b at 1\n    say readbinary p at 2')
    def test_gate(self):
        with self.assertRaises(RuntimeFault): self.run_code('let b be buffer 2\nlet p be pointer b at 0')
    def test_free(self):
        with self.assertRaises(RuntimeFault): self.run_code('let b be buffer 2\nunsafe\n    let p be pointer b at 0\n    freebuffer b\n    say readbinary p at 1')
    def test_overflow(self):
        with self.assertRaises(RuntimeFault): self.run_code('let b be buffer 2\nunsafe\n    let p be pointer b at 0\n    writebinary p with 256 at 1')
    def test_size(self):
        with self.assertRaises(RuntimeFault): self.run_code('let b be buffer 1048577')

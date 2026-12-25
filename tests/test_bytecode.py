import unittest,json
from verba.bytecode import compile_source,Op,CompileError,Compiler
class BytecodeTests(unittest.TestCase):
    def test_scalar(self):
        b=compile_source('let x be 40 plus 2\nsay x\n'); self.assertEqual([i.op for i in b.instructions],[Op.CONST,Op.CONST,Op.BINARY,Op.STORE,Op.LOAD,Op.PRINT,Op.HALT]); self.assertEqual(b.constants,(40,2))
    def test_branch(self):
        b=compile_source('if true\n    say 1\nelse\n    say 2\n'); self.assertEqual(b.instructions[1].arg,5); self.assertEqual(b.instructions[4].arg,7)
    def test_loop(self):
        b=compile_source('while true\n    break\n'); self.assertEqual(b.instructions[2].arg,4); self.assertEqual(b.instructions[3].arg,0)
    def test_reject(self):
        for s in ('define f\n    return 1\n','say true and false\n','break\n'):
            with self.assertRaises(CompileError): compile_source(s)
    def test_encoding(self):
        b=compile_source('say true\nsay 1\nsay 1\n'); self.assertEqual(len(b.constants),2); self.assertEqual(json.loads(b.encode())['version'],1); self.assertEqual(b.encode(),compile_source('say true\nsay 1\nsay 1\n').encode())
    def test_reset(self):
        c=Compiler(); c.compile('say 1\n'); self.assertEqual(c.compile('say 2\n').constants,(2,))

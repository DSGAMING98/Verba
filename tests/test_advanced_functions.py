import unittest
from verba.interpreter import run, Interpreter
from verba.runtime import RuntimeFault

class AdvancedFunctions(unittest.TestCase):
    def check(self,s,expected):
        out=[]; run(s,output_fn=out.append); self.assertEqual(out,expected)
    def test_default(self): self.check('define f with x default 7\n    return x\nsay call f\nsay f of 3',['7','3'])
    def test_default_scope(self): self.check('define f with a and b default a plus 1\n    return b\nsay f of 9',['10'])
    def test_named(self): self.check('define f with a and b\n    return a minus b\nsay call f with b as 2 next a as 8',['6'])
    def test_mixed(self): self.check('define f with a and b\n    return a plus b\nsay call f with 2 next b as 8',['10'])
    def test_rest(self): self.check('define f with rest xs as integer\n    return length of xs\nsay call f with 1 next 2 next 3\nsay call f',['3','0'])
    def test_typed(self): self.check('define f with a as integer returns integer\n    return a plus 1\nsay f of 2',['3'])
    def test_overload(self): self.check('define f with x as number\n    return 1\noverload f with x as integer\n    return 2\nsay f of 4\nsay f of 4 point 5',['2','1'])
    def test_arity_overload(self): self.check('define f with x\n    return x\noverload f with x and y\n    return x plus y\nsay f of 2\nsay call f with 2 next 3',['2','5'])
    def test_default_fresh(self): self.check('define f with x default empty list\n    append 1 to x\n    return length of x\nsay call f\nsay call f',['1','1'])
    def test_errors(self):
        for s in ['define f with x as integer\n    return x\nsay f of true','define f returns integer\n    return\ncall f','define f returns integer\n    say 1\ncall f','define f with a default 1 and b\n    return b','define f with rest a and b\n    return b','define f with rest a default 1\n    return a','define f with a\n    return a\ncall f with a as 1 next a as 2','define f with a\n    return a\ncall f with a as 1 next 2','define f with a\n    return a\ncall f with b as 1','define f with a\n    return a\ncall f with 1 next a as 2','define f with a\n    return a\noverload f with b\n    return b','overload f\n    return 1','define f with rest a as integer\n    return a\ncall f with true','define f with a as integer\n    return a\noverload f with a as string\n    return a\ncall f with true','define f with a as integer and b\n    return a\noverload f with a and b as integer\n    return b\ncall f with 1 next 2']:
            with self.subTest(s=s),self.assertRaises(RuntimeFault): run(s,output_fn=lambda x:None)
    def test_return_error_cleanup(self):
        e=Interpreter(); e.run('define f returns integer\n    return true')
        with self.assertRaises(RuntimeFault): e.run('call f')
        self.assertEqual(len(e.frames),0)
    def test_default_error_cleanup(self):
        e=Interpreter(); e.run('define f with a default missing\n    return a')
        with self.assertRaises(RuntimeFault): e.run('call f')
        self.assertEqual(len(e.frames),0)
    def test_overload_argument_once(self): self.check('define g\n    say 7\n    return 1\ndefine f with a as integer\n    return a\noverload f with a as number\n    return 2\nsay call f with call g end call',['7','1'])

import unittest
from verba.interpreter import run, Interpreter, ExecutionLimit
from verba.runtime import RuntimeFault
from verba.lexer import SyntaxFault

class Exceptions(unittest.TestCase):
    def check(self,source,expected):
        out=[]; run(source,output_fn=out.append); self.assertEqual(out,expected)
    def test_finally_normal(self): self.check('try\n    say 1\nfinally\n    say 2\n',['1','2'])
    def test_finally_fault(self):
        out=[]
        with self.assertRaises(RuntimeFault): run('try\n    raise text failed\nfinally\n    say 2\n',output_fn=out.append)
        self.assertEqual(out,['2'])
    def test_typed(self): self.check('try\n    throw NetworkError with text offline\ncatch as OtherError\n    say 0\ncatch as NetworkError message\n    say message\nfinally\n    say 2\n',['offline','2'])
    def test_fallback(self): self.check('try\n    throw OtherError with text bad\ncatch as NetworkError\n    say 0\ncatch message\n    say message\n',['bad'])
    def test_assert(self): self.check('assert true\ntry\n    assert false\ncatch as AssertionError\n    say 1\n',['1'])
    def test_assert_type(self):
        with self.assertRaises(RuntimeFault): run('assert 1\n')
    def test_return_cleanup(self): self.check('define f\n    try\n        return 7\n    finally\n        say 1\nsay call f\n',['1','7'])
    def test_break_cleanup(self): self.check('while true\n    try\n        break\n    finally\n        say 1\n',['1'])
    def test_continue_cleanup(self): self.check('repeat 2 times\n    try\n        continue\n    finally\n        say 1\n',['1','1'])
    def test_trace(self): self.check('define f\n    raise text bad\ntry\n    call f\ncatch\n    trace\n',['Line 2, column 5: bad','Called at line 4, column 5'])
    def test_trace_outside(self):
        with self.assertRaises(RuntimeFault): run('trace\n')
    def test_unmatched(self):
        with self.assertRaises(RuntimeFault) as e: run('try\n    throw OtherError with text bad\ncatch as NetworkError\n    say 0\n')
        self.assertEqual(e.exception.category,'OtherError')
    def test_invalid_handlers(self):
        for source in ('try\n    say 1\n','try\n    say 1\ncatch\n    say 2\ncatch as Error\n    say 3\n'):
            with self.subTest(source=source), self.assertRaises(SyntaxFault): run(source)
    def test_generator_typed(self): self.check('generate f\n    try\n        throw Error with text bad\n    catch as Error msg\n        yield msg\nsay collect call f\n',['[bad]'])
    def test_generator_finally_rejected(self):
        with self.assertRaises(RuntimeFault): run('generate f\n    try\n        yield 1\n    finally\n        say 2\nsay collect call f\n')
    def test_budget(self):
        with self.assertRaises(ExecutionLimit): run('try\n    while true\n        say 1\ncatch\n    say 2\n',output_fn=lambda x:None,max_steps=20)
    def test_nested_trace_cleanup(self):
        e=Interpreter(output_fn=lambda x:None); e.run('try\n    raise text bad\ncatch\n    try\n        raise text inner\n    catch\n        trace\n    trace\n'); self.assertIsNone(e.active_fault)

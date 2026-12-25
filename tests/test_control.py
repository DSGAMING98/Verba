import unittest
from verba.interpreter import Interpreter, run
from verba.runtime import RuntimeFault

class ControlTests(unittest.TestCase):
    def check(self, source, expected):
        out=[]; run(source, output_fn=out.append); self.assertEqual(out,expected)
    def test_if(self): self.check('if true\n    say 1\nelse\n    say missing',['1'])
    def test_else(self): self.check('if false\n    say missing\nelse\n    say 2',['2'])
    def test_elif(self): self.check('if false\n    say 1\nelse if true\n    say 2\nelse if missing\n    say 3',['2'])
    def test_no_branch(self): self.check('if false\n    say missing',[])
    def test_nested_if(self): self.check('if true\n    if false\n        say 1\n    else\n        say 2\n    say 3',['2','3'])
    def test_while(self): self.check('let x be 1\nwhile x at most 3\n    say x\n    let x be x plus 1',['1','2','3'])
    def test_while_zero(self): self.check('while false\n    say missing',[])
    def test_repeat(self): self.check('repeat 2 times\n    say 7',['7','7'])
    def test_repeat_zero(self): self.check('repeat 0 times\n    say missing',[])
    def test_repeat_expression(self): self.check('repeat 2 times 3 times\n    say 1',['1']*6)
    def test_repeat_once(self): self.check('let n be 3\nrepeat n times\n    let n be 0\n    say n',['0']*3)
    def test_break(self): self.check('repeat 5 times\n    say 1\n    break\n    say missing\nsay 2',['1','2'])
    def test_continue(self): self.check('repeat 3 times\n    say 1\n    continue\n    say missing',['1']*3)
    def test_while_continue(self): self.check('let x be 0\nwhile x below 3\n    let x be x plus 1\n    if x equals 2\n        continue\n    say x',['1','3'])
    def test_nested_break(self): self.check('repeat 2 times\n    repeat 3 times\n        say 1\n        break\n    say 2',['1','2']*2)
    def test_nested_continue(self): self.check('repeat 2 times\n    repeat 2 times\n        continue\n    say 3',['3','3'])
    def test_invalid_counts(self):
        for value in ('negative 1','true','2 point 0','text hi end text','nothing'):
            with self.subTest(value=value), self.assertRaises(RuntimeFault): run(f'repeat {value} times\n    say 1')
    def test_invalid_conditions(self):
        for keyword in ('if','while'):
            with self.subTest(keyword=keyword), self.assertRaises(RuntimeFault): run(f'{keyword} 1\n    say 1')
    def test_outside_loop(self):
        for keyword in ('break','continue'):
            with self.subTest(keyword=keyword), self.assertRaises(RuntimeFault): run(keyword)
    def test_cleanup(self):
        engine=Interpreter()
        with self.assertRaises(RuntimeFault): engine.run('repeat 1 times\n    say missing')
        self.assertEqual(engine.loop_depth,0)
        with self.assertRaises(RuntimeFault): engine.run('break')
    def test_scope(self): self.check('if true\n    let x be 2\nsay x',['2'])
    def test_factorial_iterative(self): self.check('let n be 5\nlet result be 1\nwhile n above 0\n    let result be result times n\n    let n be n minus 1\nsay result',['120'])

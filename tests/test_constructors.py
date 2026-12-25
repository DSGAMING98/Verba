import unittest
from verba.interpreter import run, Interpreter
from verba.runtime import RuntimeFault
from verba.lexer import SyntaxFault

BASE='''class Person
    let age as integer be 0
    static let count as integer be 0
    static constant label be text People
    constructor with age as integer default 19
        let self age be age
        let Person count be Person count plus 1
    static define total returns integer
        return Person count
'''
class Constructors(unittest.TestCase):
    def check(self,source,expected):
        out=[]; run(source,output_fn=out.append); self.assertEqual(out,expected)
    def test_default(self): self.check(BASE+'let p be new Person\nsay p age\n',['19'])
    def test_positional(self): self.check(BASE+'let p be new Person with 23\nsay p age\n',['23'])
    def test_named(self): self.check(BASE+'let p be new Person with age as 25\nsay p age\n',['25'])
    def test_static(self): self.check(BASE+'let p be new Person\nlet q be new Person\nsay call Person total\nsay Person label\n',['2','People'])
    def test_static_write(self): self.check(BASE+'let Person count be 8\nsay call Person total\n',['8'])
    def test_overloads(self): self.check('class A\n    let x be 0\n    constructor with x as integer\n        let self x be x\n    constructor with x as string\n        let self x be x\nlet a be new A with 3\nlet b be new A with text hi\nsay a x\nsay b x\n',['3','hi'])
    def test_nested(self): self.check(BASE+'say typeof group new Person with 3 end new end group\n',['object'])
    def test_invalid(self):
        for tail in ('let p be new Person with text bad','let p be new Person with age as 1 next age as 2','let Person count be text bad','let Person label be text bad','say Person age','let p be new Person\nsay p count'):
            with self.subTest(tail=tail),self.assertRaises(RuntimeFault): run(BASE+tail+'\n')
    def test_no_constructor_args(self):
        with self.assertRaises(RuntimeFault): run('class A\n    let x be 0\nlet a be new A with 1\n')
    def test_return_value(self):
        with self.assertRaises(RuntimeFault): run('class A\n    constructor\n        return 1\nlet a be new A\n')
    def test_duplicate(self):
        with self.assertRaises(RuntimeFault): run('class A\n    constructor with x\n        return\n    constructor with y\n        return\n')
    def test_static_constructor(self):
        with self.assertRaises(RuntimeFault): run('class A\n    static constructor\n        return\n')
    def test_cleanup(self):
        e=Interpreter(output_fn=lambda x:None)
        with self.assertRaises(RuntimeFault): e.run('class A\n    constructor\n        throw Failed with text bad\nlet a be new A\n')
        self.assertEqual(len(e.frames),0); self.assertIsNone(e.environment.parent)
        with self.assertRaises(RuntimeFault): e.run('say a\n')
    def test_static_once(self): self.check('class A\n    static let values be empty list\nlet a be new A\nlet v be A values\nappend 1 to v\nlet b be new A\nsay A values\n',['[1]'])

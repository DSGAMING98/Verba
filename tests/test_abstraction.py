import unittest
from verba.interpreter import run
from verba.runtime import RuntimeFault

I='interface Speaker\n    abstract speak returns string\n'
A='abstract class Animal\n    abstract speak returns string\n'
T='trait Greeting\n    define greet returns string\n        return text Hello\n'
class Abstraction(unittest.TestCase):
    def check(self,src,expected):
        out=[]; run(src,output_fn=out.append); self.assertEqual(out,expected)
    def test_interface(self): self.check(I+'class Dog implements Speaker\n    define speak returns string\n        return text Woof\nlet d be new Dog\nsay call d speak\n',['Woof'])
    def test_abstract(self): self.check(A+'class Dog extends Animal\n    override speak returns string\n        return text Woof\nlet d be new Dog\nsay call d speak\n',['Woof'])
    def test_trait(self): self.check(T+'class Dog uses Greeting\n    let x be 1\nlet d be new Dog\nsay call d greet\n',['Hello'])
    def test_incomplete(self):
        for src in (I+'class Dog implements Speaker\n    let x be 1\n', A+'class Dog extends Animal\n    let x be 1\n'):
            with self.subTest(src=src), self.assertRaises(RuntimeFault): run(src)
    def test_instantiation(self):
        for src,name in ((I,'Speaker'),(A,'Animal'),(T,'Greeting')):
            with self.subTest(name=name), self.assertRaises(RuntimeFault): run(src+'let x be new '+name+'\n')
    def test_wrong_signature(self):
        with self.assertRaises(RuntimeFault): run(I+'class Dog implements Speaker\n    define speak returns integer\n        return 1\n')
    def test_private_contract(self):
        with self.assertRaises(RuntimeFault): run(I+'class Dog implements Speaker\n    private define speak returns string\n        return text Woof\n')
    def test_trait_conflict(self):
        with self.assertRaises(RuntimeFault): run(T+T.replace('Greeting','Other')+'class Dog uses Greeting next Other\n    let x be 1\n')
    def test_trait_requirement(self): self.check('trait T\n    abstract speak returns string\n    define greet returns string\n        return call self speak\nclass Dog uses T\n    define speak returns string\n        return text Woof\nlet d be new Dog\nsay call d greet\n',['Woof'])
    def test_deferred_contract(self): self.check(I+'abstract class Animal implements Speaker\n    let x be 1\nclass Dog extends Animal\n    define speak returns string\n        return text Woof\nlet d be new Dog\nsay call d speak\n',['Woof'])
    def test_invalid_declarations(self):
        for src in ('class A\n    abstract speak\n','interface A\n    let x be 1\n','trait A\n    private define f\n        return 1\n',I+'class A extends Speaker\n    let x be 1\n'):
            with self.subTest(src=src), self.assertRaises(RuntimeFault): run(src)

import unittest
from verba.interpreter import run, Interpreter
from verba.runtime import RuntimeFault

class Batch21(unittest.TestCase):
    def check(self,s,expected):
        out=[]; run(s,output_fn=out.append); self.assertEqual(out,expected)
    def test_list(self): self.check('let a be list of type integer with 1 next 2\nappend 3 to a\nsay a',['[1, 2, 3]'])
    def test_list_reject(self):
        for s in ['let a be list of type integer with true','let a be list of type integer with 1\nappend true to a','let a be list of type integer with 1\nput true at 0 in a']:
            with self.subTest(s=s),self.assertRaises(RuntimeFault): run(s)
    def test_map(self): self.check('let a be map of type integer with text x end text holds 1 end map\nsay item text x end text in a',['1'])
    def test_map_reject(self):
        with self.assertRaises(RuntimeFault): run('let a be map of type integer with text x end text holds true end map')
    def test_inheritance(self): self.check('class Base of type T\n    define echo with x as T returns T\n        return x\nclass Child of type U extends Base of type U\n    define hello\n        return 1\nlet a be new Child of type integer\nsay call a echo with 42',['42'])
    def test_cache(self):
        i=Interpreter(); i.run('class Box of type T\n    let x be 1\nlet a be new Box of type integer\nlet b be new Box of type integer'); g=i.environment.bindings['Box']; self.assertEqual(len(g.cache),1); self.assertIs(i.environment.bindings['a'].cls,i.environment.bindings['b'].cls)
    def test_nominal(self): self.check('class Base\n    let x be 1\nclass Child extends Base\n    let y be 2\ndefine f of type T as Base with x as T returns T\n    return x\nlet a be new Child\nsay typeof call f with a',['object'])
    def test_nominal_reject(self):
        with self.assertRaises(RuntimeFault): run('class Base\n    let x be 1\ndefine f of type T as Base with x as T returns T\n    return x\ncall f with 1')
    def test_operator(self): self.check('class Box\n    define operatorPlus with x as integer returns integer\n        return x plus 1\nlet a be new Box\nsay a plus 2',['3'])
    def test_reflection(self): self.check('class Box\n    let x be 1\nlet b be new Box\nsay classof b\nsay classof 1',['Box','integer'])
    def test_composition_delegation(self): self.check('class Engine\n    define start returns integer\n        return 7\nclass Car\n    private let engine be new Engine\n    define start returns integer\n        let e be self engine\n        return call e start\nlet c be new Car\nsay call c start',['7'])

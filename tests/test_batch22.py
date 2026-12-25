import unittest
from verba.interpreter import run
from verba.runtime import RuntimeFault

class Batch22(unittest.TestCase):
    def check(self,s,expected):
        out=[];run(s,output_fn=out.append);self.assertEqual(out,expected)
    def test_copy(self):
        self.check('class Box\n    let x be 1\nlet a be new Box\nlet b be copyof a\nlet b x be 2\nsay a x\nsay b x',['1','2'])
    def test_cleanup(self):
        self.check('class Box\n    define cleanup\n        say text Closed\nlet a be new Box\ndispose a\ndispose a',['Closed'])
    def test_disposed_alias(self):
        with self.assertRaises(RuntimeFault): run('class Box\n    let x be 1\nlet a be new Box\nlet b be a\ndispose a\nsay b x')
    def test_reflection(self):
        self.check('class Base\n    private let secret be 1\n    let x be 2\nclass Child extends Base\n    let y be 3\nlet a be new Child\nsay parents a\nsay membersof a',['[Base]','[x, y]'])
    def test_operators(self):
        for op,method in [('minus','Minus'),('times','Times'),('divided by','Divide'),('divided whole by','FloorDivide'),('mod','Mod'),('power','Power'),('bit and','BitAnd'),('bit or','BitOr'),('bit xor','BitXor')]:
            with self.subTest(op=op): self.check(f'class Box\n    define operator{method} with x as integer returns integer\n        return 7\nlet a be new Box\nsay a {op} 2',['7'])
    def test_comparison(self):
        self.check('class Box\n    define operatorEquals with x returns boolean\n        return true\nlet a be new Box\nsay a equals 2',['true'])
    def test_generic_contract(self):
        self.check('interface Echo\n    abstract echo with x as integer returns integer\nclass Box of type T implements Echo\n    define echo with x as T returns T\n        return x\nlet a be new Box of type integer\nsay call a echo with 7',['7'])
    def test_interface_constraint(self):
        self.check('interface Echo\n    abstract echo returns integer\nclass Box implements Echo\n    define echo returns integer\n        return 7\ndefine f of type T as Echo with x as T returns T\n    return x\nlet a be new Box\nlet b be call f with a\nsay call b echo',['7'])

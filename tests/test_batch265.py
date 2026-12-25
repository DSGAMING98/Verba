import unittest
from verba.interpreter import run
from verba.runtime import RuntimeFault
class AuditTests(unittest.TestCase):
    def check(self,s,expected):
        out=[];run(s,output_fn=out.append);self.assertEqual(out,expected)
    def test_pack(self):
        self.check('let v be list 258 next 7\nlet w be list 2 next 1\nlet b be packbinary v with w\nsay b\nsay unpackbinary b with w',['020107','[258, 7]'])
    def test_invalid_pack(self):
        for v,w in [('256','1'),('1','3'),('1 next 2','1')]:
            with self.subTest(v=v,w=w),self.assertRaises(RuntimeFault): run(f'let v be list {v}\nlet w be list {w}\nsay packbinary v with w')
    def test_unpack_size(self):
        with self.assertRaises(RuntimeFault): run('let b be buffer 2\nlet w be list 1\nsay unpackbinary b with w')
    def test_remaining_operators(self):
        for op,method in [('differs','Differs'),('above','Above'),('below','Below'),('at least','AtLeast'),('at most','AtMost'),('contains','Contains')]:
            with self.subTest(op=op): self.check(f'class Box\n    define operator{method} with x returns boolean\n        return true\nlet a be new Box\nsay a {op} 2',['true'])
    def test_shift(self):
        for direction in ['left','right']:
            with self.subTest(direction=direction): self.check(f'class Box\n    define operatorShift{direction.title()} with x returns integer\n        return 7\nlet a be new Box\nsay shift a {direction} by 2',['7'])
    def test_negative(self):
        self.check('class Box\n    define operatorNegative returns integer\n        return 7\nlet a be new Box\nsay negative a',['7'])

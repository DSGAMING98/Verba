import unittest
from types import SimpleNamespace
from verba.dbops import DatabaseEngine
from verba.fileops import array
from verba.runtime import RuntimeFault
from verba.interpreter import Interpreter
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.db=DatabaseEngine(); self.op('open'); self.op('execute','CREATE TABLE t (v TEXT)',array([]))
    def tearDown(self):
        if self.db.connection is not None: self.op('close')
    def op(self,n,*a): return self.db.op(n,array(a),SimpleNamespace(line=1,column=1))
    def insert(self,v): return self.op('execute','INSERT INTO t VALUES (?)',array([v]))
    def rows(self): return [list(r) for r in self.op('query','SELECT v FROM t',array([]))]
    def test_parameters(self):
        self.assertEqual(self.insert("x'); DROP TABLE t; --"),1); self.assertEqual(self.rows(),[["x'); DROP TABLE t; --"]])
    def test_commit(self):
        self.op('begin'); self.insert('a'); self.assertTrue(self.op('active')); self.op('commit'); self.assertEqual(self.rows(),[['a']]); self.assertFalse(self.op('active'))
    def test_rollback(self):
        self.op('begin'); self.insert('a'); self.op('rollback'); self.assertEqual(self.rows(),[])
    def test_invalid(self):
        for sql in ('ATTACH DATABASE \'/tmp/verba.db\' AS x','PRAGMA database_list','SELECT missing FROM t','SELECT 1; SELECT 2'):
            with self.assertRaises(RuntimeFault): self.op('query',sql,array([]))
    def test_lifecycle(self):
        with self.assertRaises(RuntimeFault): self.op('open')
        self.op('close')
        with self.assertRaises(RuntimeFault): self.rows()
    def test_language(self):
        out=[]; Interpreter(output_fn=out.append).run('say dbop text open end text with empty list\nsay dbop text close end text with empty list'); self.assertEqual(out,['true','true'])

import unittest
from verba.interpreter import Interpreter, ExecutionLimit
from verba.diagnostics import Diagnostics, format_fault
from verba.runtime import RuntimeFault

class DiagnosticTests(unittest.TestCase):
    def test_counts(self):
        d=Diagnostics(True); e=Interpreter(diagnostics=d,output_fn=lambda x:None)
        e.run('say 1\n'); self.assertEqual(d.total,e.steps); self.assertEqual(d.counts['say'],1)
        e.run('say 2\n'); self.assertEqual(d.counts['say'],1)
    def test_logs(self):
        out=[]; e=Interpreter(diagnostics=Diagnostics(level='info',sink=out.append))
        e.run('log debug with text hidden end text\nlog info with text visible end text\n')
        self.assertEqual(len(out),1); self.assertIn('visible',out[0])
    def test_invalid_level(self):
        with self.assertRaises(RuntimeFault): Interpreter().run('log bogus with 1\n')
    def test_trace(self):
        with self.assertRaises(RuntimeFault) as cm:
            Interpreter().run('define fail\n    raise text broken end text\ncall fail\n')
        self.assertIn('Called at line 3',format_fault(cm.exception))
    def test_budget(self):
        d=Diagnostics(True)
        with self.assertRaises(ExecutionLimit): Interpreter(max_steps=3,diagnostics=d).run('while true\n    say 1\n')
        self.assertEqual(d.total,4)
    def test_disabled(self):
        d=Diagnostics(); Interpreter(diagnostics=d).run('log info with 1\n'); self.assertEqual(d.total,0)

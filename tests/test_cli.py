import unittest, subprocess, sys, os
from verba.interpreter import Interpreter, ExecutionLimit
from verba.cli import repl

class CLITests(unittest.TestCase):
    def cli(self,*args,source=''):
        return subprocess.run([sys.executable,'-m','verba',*args],input=source,text=True,capture_output=True,timeout=5)
    def test_version(self): self.assertIn('0.1.0rc1',self.cli('--version').stdout)
    def test_file(self): self.assertEqual(self.cli('examples/collections.vrb').stdout,'[1, 2, 3, 4, 5]\n3\n')
    def test_stdin(self): self.assertEqual(self.cli('-',source='say 2 plus 3').stdout,'5\n')
    def test_check(self): self.assertEqual(self.cli('--check','-',source='say missing').stdout,'Syntax OK\n')
    def test_bad_syntax(self): self.assertEqual(self.cli('--check','-',source='say').returncode,1)
    def test_missing_file(self): self.assertEqual(self.cli('missing.vrb').returncode,1)
    def test_runtime_error(self): self.assertIn('Unknown name',self.cli('-',source='say missing').stderr)
    def test_invalid_limit(self): self.assertEqual(self.cli('--max-steps','0','-').returncode,2)
    def test_limit(self): self.assertIn('step limit exceeded',self.cli('--max-steps','20','-',source='while true\n    say 1').stderr)
    def test_uncatchable(self):
        with self.assertRaises(ExecutionLimit): Interpreter(max_steps=20,output_fn=lambda x:None).run('try\n    while true\n        say 1\ncatch problem\n    say problem')
    def test_reset(self):
        out=[]; e=Interpreter(max_steps=10,output_fn=out.append)
        for _ in range(10): e.run('say 1')
        self.assertEqual(out,['1']*10)
    def test_repl(self):
        out=[]; lines=iter(['let x be 3','repeat 2 times','    say x','','exit'])
        self.assertEqual(repl(Interpreter(output_fn=out.append),lambda _:next(lines),out.append),0)
        self.assertEqual(out[1:],['3','3'])
    def test_repl_recovery(self):
        out=[]; lines=iter(['say missing','say 7','exit'])
        repl(Interpreter(output_fn=out.append),lambda _:next(lines),out.append)
        self.assertIn('Unknown name',out[1]); self.assertEqual(out[2],'7')

"""Opt-in execution counters and structured diagnostic messages."""
from collections import Counter
from .runtime import RuntimeFault

LEVELS = {'debug':10,'info':20,'warn':30,'error':40,'off':100}

class Diagnostics:
    def __init__(self, profile=False, level='off', sink=lambda message: None):
        self.profile=profile
        self.level=LEVELS[level]
        self.sink=sink
        self.reset()

    def reset(self):
        self.counts=Counter()
        self.total=0

    def tick(self,node):
        if self.profile:
            self.total+=1
            self.counts[node.kind]+=1

    def log(self,level,message,token):
        if level not in LEVELS or level=='off':
            raise RuntimeFault('Invalid log level',token)
        if LEVELS[level]>=self.level:
            self.sink(f'{level.upper()} line {token.line}: {message[:4096]!r}')

    def report(self):
        return '\n'.join([f'Profile: {self.total} AST steps',*(f'{k}: {v}' for k,v in sorted(self.counts.items()))])

def format_fault(fault):
    return '\n'.join([str(fault),*(f'Called at line {line}, column {column}' for line,column in getattr(fault,'trace',()))])

"""Explicitly authorized OS metadata, isolated environment and process execution."""
import os
import platform
import subprocess
from pathlib import Path
from .runtime import RuntimeFault
from .structures import Array
from .fileops import array

class OSEngine:
    def __init__(self, enabled=False, executables=()):
        self.enabled=enabled
        self.environment={}
        self.executables={str(Path(p).resolve()) for p in executables}
    def op(self,name,args,token):
        try:
            if not self.enabled: raise ValueError('OS access disabled')
            if not isinstance(args,Array): raise ValueError('Expected argument list')
            a=list(args)
            if name=='system' and not a: return platform.system()
            if name=='architecture' and not a: return platform.machine()
            if name=='pid' and not a: return os.getpid()
            if name=='cpus' and not a: return os.cpu_count() or 1
            if name in ('getenv','setenv','unsetenv'):
                if len(a)!=(2 if name=='setenv' else 1) or type(a[0]) is not str or not a[0] or len(a[0])>128 or '=' in a[0] or '\x00' in a[0]: raise ValueError('Invalid environment key')
                if name=='getenv': return self.environment.get(a[0])
                if name=='unsetenv': return self.environment.pop(a[0],None) is not None
                if type(a[1]) is not str or len(a[1])>4096 or '\x00' in a[1]: raise ValueError('Invalid environment value')
                if len(self.environment)>=128 and a[0] not in self.environment: raise ValueError('Environment limit')
                self.environment[a[0]]=a[1]; return True
            if name=='run' and len(a)==2 and type(a[0]) is str and isinstance(a[1],Array):
                path=str(Path(a[0]).resolve())
                if path not in self.executables: raise ValueError('Executable not approved')
                argv=list(a[1])
                if len(argv)>32 or any(type(x) is not str or len(x)>4096 or '\x00' in x for x in argv): raise ValueError('Invalid process arguments')
                if os.name=='nt' and Path(path).suffix.lower() in ('.bat','.cmd'): raise ValueError('Shell scripts not supported')
                result=subprocess.run([path,*argv],shell=False,env=dict(self.environment),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2,check=False)
                return result.returncode
            raise ValueError('Unknown OS operation or invalid arguments')
        except (ValueError,TypeError,OSError,subprocess.SubprocessError) as e:
            raise RuntimeFault(str(e),token,'OSError') from None

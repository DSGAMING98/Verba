"""Opt-in C ABI calls through a fixed, audited symbol registry."""
import ctypes
import ctypes.util
import math
from .runtime import RuntimeFault

# Fixed signatures prevent callers from supplying incompatible ABI declarations.
SIGNATURES = {'abs': ('c', ctypes.c_int, (ctypes.c_int,)),
              'sqrt': ('m', ctypes.c_double, (ctypes.c_double,)),
              'cos': ('m', ctypes.c_double, (ctypes.c_double,)),
              'pow': ('m', ctypes.c_double, (ctypes.c_double, ctypes.c_double))}

class NativeBridge:
    def __init__(self): self.functions = {}; self.libraries = {}
    def call(self, name, args, token):
        if not isinstance(name,str) or name not in SIGNATURES:
            raise RuntimeFault('Native symbol not permitted',token)
        library, result, types = SIGNATURES[name]
        if len(args)!=len(types): raise RuntimeFault('Native argument count mismatch',token)
        converted=[]
        for arg,typ in zip(args,types):
            if typ is ctypes.c_int:
                bits=ctypes.sizeof(typ)*8
                if type(arg) is not int or not -(2**(bits-1))+1<=arg<2**(bits-1):
                    raise RuntimeFault('Native integer out of range',token)
            else:
                try: valid=type(arg) in (int,float) and math.isfinite(float(arg))
                except OverflowError: valid=False
                if not valid: raise RuntimeFault('Expected finite native number',token)
                arg=float(arg)
            converted.append(arg)
        try:
            if name not in self.functions:
                if library not in self.libraries:
                    path=ctypes.util.find_library(library)
                    if not path: raise OSError('Native library unavailable')
                    self.libraries[library]=ctypes.CDLL(path)
                fn=getattr(self.libraries[library],name); fn.argtypes=types; fn.restype=result
                self.functions[name]=fn
            value=self.functions[name](*converted)
        except (OSError,AttributeError,ValueError,ctypes.ArgumentError) as exc:
            raise RuntimeFault('Native call failed: '+str(exc),token) from None
        if isinstance(value,float) and not math.isfinite(value): raise RuntimeFault('Nonfinite native result',token)
        return value

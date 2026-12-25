"""Finite real arithmetic and interpreter-local deterministic randomness."""
import math
import statistics
from .runtime import RuntimeFault
from .structures import Array

def real(x):
    return type(x) in (int,float) and math.isfinite(x)

def compute(name, args, rng, token):
    try:
        if type(name) is not str or not isinstance(args,Array): raise ValueError('Expected operation name and argument list')
        a=list(args)
        unary={'sqrt':math.sqrt,'sin':math.sin,'cos':math.cos,'tan':math.tan,'log':math.log,'log10':math.log10,'exp':math.exp,'floor':math.floor,'ceil':math.ceil,'abs':abs}
        stats={'sum':math.fsum,'mean':statistics.mean,'median':statistics.median,'variance':statistics.variance,'stdev':statistics.stdev,'min':min,'max':max,'populationvariance':statistics.pvariance}
        if name=='seed':
            if len(a)!=1 or type(a[0]) is not int: raise ValueError('Expected integer seed')
            rng.seed(a[0]); return None
        if name=='random' and not a: return rng.random()
        if name=='randint':
            if len(a)!=2 or any(type(x) is not int for x in a): raise ValueError('Expected two integers')
            return rng.randint(*a)
        if name=='pi' and not a: return math.pi
        if name=='e' and not a: return math.e
        if name in ('dot','vectoradd'):
            if len(a)!=2 or any(not isinstance(x,Array) for x in a): raise ValueError('Expected two vectors')
            x,y=map(list,a)
            if len(x)!=len(y) or not all(real(z) for z in x+y): raise ValueError('Expected equal finite numeric vectors')
            if name=='dot': result=math.fsum(i*j for i,j in zip(x,y))
            else:
                result=Array()
                for i,j in zip(x,y):
                    z=i+j
                    if not real(z): raise ValueError('Nonfinite result')
                    result.append(z)
                return result
        else:
            if not all(real(x) for x in a): raise ValueError('Expected finite numbers')
            if name in unary and len(a)==1: result=unary[name](a[0])
            elif name in stats and a: result=stats[name](a)
            elif name=='pow' and len(a)==2: result=math.pow(*a)
            elif name=='gcd' and len(a)==2 and all(type(x) is int for x in a): result=math.gcd(*a)
            elif name=='factorial' and len(a)==1 and type(a[0]) is int and 0<=a[0]<=1000: result=math.factorial(a[0]); return result
            else: raise ValueError('Unknown operation or invalid arguments')
        if not real(result): raise ValueError('Nonfinite result')
        return result
    except (ValueError,TypeError,OverflowError,ZeroDivisionError) as e:
        raise RuntimeFault(str(e),token,'NumericError') from None

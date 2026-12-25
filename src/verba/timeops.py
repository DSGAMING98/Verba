"""Calendar arithmetic and bounded synchronous scheduling."""
from datetime import date, datetime, timedelta, timezone
import calendar
import time
from .structures import Array
from .runtime import RuntimeFault

class TimeEngine:
    def __init__(self, clock=time.monotonic, sleeper=time.sleep):
        self.clock=clock
        self.sleeper=sleeper
        self.start=clock()
    def op(self,name,args,token):
        try:
            if type(name) is not str or not isinstance(args,Array): raise ValueError('Expected operation and list')
            a=list(args)
            if name=='now' and not a: return datetime.now(timezone.utc).isoformat()
            if name=='today' and not a: return datetime.now(timezone.utc).date().isoformat()
            if name=='elapsed' and not a: return self.clock()-self.start
            if name=='sleep' and len(a)==1 and type(a[0]) in (int,float) and 0<=a[0]<=1:
                self.sleeper(a[0]); return None
            if name=='leap' and len(a)==1 and type(a[0]) is int and 1<=a[0]<=9999: return calendar.isleap(a[0])
            if name=='monthdays' and len(a)==2 and all(type(x) is int for x in a) and 1<=a[0]<=9999 and 1<=a[1]<=12: return calendar.monthrange(*a)[1]
            if name=='weekday' and len(a)==1 and type(a[0]) is str: return date.fromisoformat(a[0]).isoweekday()
            if name=='adddays' and len(a)==2 and type(a[0]) is str and type(a[1]) is int: return (date.fromisoformat(a[0])+timedelta(days=a[1])).isoformat()
            if name=='daysbetween' and len(a)==2 and all(type(x) is str for x in a): return (date.fromisoformat(a[1])-date.fromisoformat(a[0])).days
            if name in ('timestamp','utc','addseconds') and len(a)==(2 if name=='addseconds' else 1) and type(a[0]) is str:
                d=datetime.fromisoformat(a[0]);
                if d.utcoffset() is None: raise ValueError('Timezone offset required')
                if name=='timestamp': return d.timestamp()
                if name=='utc': return d.astimezone(timezone.utc).isoformat()
                if type(a[1]) is int: return (d.astimezone(timezone.utc)+timedelta(seconds=a[1])).isoformat()
            raise ValueError('Unknown operation or invalid arguments')
        except (ValueError,TypeError,OverflowError,OSError) as e:
            raise RuntimeFault(str(e),token,'TimeError') from None

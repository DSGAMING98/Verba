from verba.bytecode import compile_source
from verba.vm import VM
from time import perf_counter
from statistics import median
source='let x be 0\nwhile x below 5000\n    increase x by 1 plus 1\nsay x\n'
for opt in (False,True):
    code=compile_source(source,opt); times=[]
    for _ in range(7):
        out=[]; vm=VM(out.append); start=perf_counter(); vm.run(code); times.append(perf_counter()-start)
        assert out==['5000']
    print(opt,len(code.instructions),vm.steps,median(times))

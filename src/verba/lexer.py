"""Hand-written scanner with source positions and indentation stack."""
from dataclasses import dataclass
from .structures import Array, Stack

KEYWORDS = frozenset('log import export osop dbop cryptoop netop timeop fileop stringop calculate async await channel send receive parallel atomic atomicread atomicadd spawn awaitworker synchronized nativecall packbinary unpackbinary unsafe buffer pointer readbinary writebinary freebuffer binarylength own move borrow mutable readloan writeloan memorylive memorytotal reclaim deepcopyof storageof membersof parents dispose copyof classof type abstract interface trait implements uses extends override public private protected constructor static class object new self finally assert throw trace generate yield iterator iterate advance exhausted take skip chain enumerate zip collect comprehend where tuple set range enum record unpack union intersection difference through step lambda function transform select fold compose partial using default returns rest overload power whole bit xor shift left right contains same match case otherwise choose then constant as integer decimal boolean string any typeof cast let be say ask join empty increase decrease return break continue raise append to put at in note if else while repeat times for each define with and try catch or not equals differs above below least most plus minus divided by mod negative number of true false nothing call end next list map holds point text group item length'.split())

@dataclass(frozen=True)
class Token:
    kind: str
    value: object
    line: int
    column: int

class SyntaxFault(Exception):
    def __init__(self, message, line, column):
        self.line, self.column = line, column
        super().__init__(f'Line {line}, column {column}: {message}')

def letter(c): return 'a' <= c <= 'z' or 'A' <= c <= 'Z'
def digit(c): return '0' <= c <= '9'
def wordchar(c): return letter(c) or digit(c)

def scan(source):
    out, levels = Array(), Stack()
    levels.push(0)
    lines = source.splitlines()
    for row, line in enumerate(lines, 1):
        def emit(kind, value, col): out.append(Token(kind, value, row, col+1))
        i = 0
        while i < len(line) and line[i] == ' ': i += 1
        if i == len(line): continue
        if line[i] == '\t': raise SyntaxFault('Tabs are not allowed', row, i+1)
        if line[i:] == 'note' or line[i:].startswith('note '): continue
        if i % 4: raise SyntaxFault('Indentation must use four spaces', row, i+1)
        if i > levels.peek():
            if i != levels.peek()+4: raise SyntaxFault('Indentation jumped a level', row, i+1)
            levels.push(i); emit('INDENT', None, 0)
        while i < levels.peek(): levels.pop(); emit('DEDENT', None, i)
        while i < len(line):
            c = line[i]; start = i
            if c == ' ': i += 1; continue
            if letter(c):
                i += 1
                while i < len(line) and wordchar(line[i]): i += 1
                word = line[start:i]
                if word == 'text':
                    if i == len(line): emit('TEXT', '', start); continue
                    if line[i] != ' ': raise SyntaxFault('Expected text body', row, i+1)
                    begin = i+1; j = begin
                    while j < len(line):
                        if (j == begin or line[j-1] == ' ') and line.startswith('end text', j) and (j+8 == len(line) or line[j+8] == ' '): break
                        j += 1
                    if j == len(line):
                        # In a join expression, the first standalone with separates the text.
                        if line[:start].split()[-1:] == ['join']:
                            boundary = line.find(' with ', begin)
                            if boundary >= 0:
                                emit('TEXT', line[begin:boundary], start); i = boundary+1; continue
                        emit('TEXT', line[begin:], start); i = len(line); continue
                    body = line[begin:j-1] if j > begin else ''
                    emit('TEXT', body, start); i = j+8
                else: emit(word if word in KEYWORDS else 'ID', word, start)
            elif digit(c):
                i += 1
                while i < len(line) and digit(line[i]): i += 1
                if i < len(line) and letter(line[i]): raise SyntaxFault('Separate numbers and words with spaces', row, i+1)
                emit('NUMBER', line[start:i], start)
            else: raise SyntaxFault(f'Unexpected character {c!r}', row, i+1)
        emit('NEWLINE', None, len(line))
    row = len(lines)+1
    while len(levels)>1: levels.pop(); out.append(Token('DEDENT',None,row,1))
    out.append(Token('EOF',None,row,1))
    return out

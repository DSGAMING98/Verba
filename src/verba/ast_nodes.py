from dataclasses import dataclass

@dataclass(frozen=True)
class Node:
    kind: str
    token: object
    children: tuple = ()
    value: object = None

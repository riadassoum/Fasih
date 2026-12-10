"""A reader for RHVoice's binary .fst files, enough to test the language data that ships without building anything:
what a transducer outputs for an input, and whether it has a loop that reads no input (which makes the engine hang)."""
import struct


class Fst:
    def __init__(self, path):
        d = open(path, "rb").read()
        o = 0
        n, = struct.unpack_from(">H", d, o); o += 2
        self.sym = {0: "", 1: "?"}
        for i in range(n):
            l = d[o]; o += 1
            self.sym[i + 2] = d[o:o + l].decode("utf-8"); o += l
        self.code = {v: k for k, v in self.sym.items() if k > 1}
        ns, = struct.unpack_from(">I", d, o); o += 4
        self.final, self.arcs = [], []
        for _ in range(ns):
            f, na = struct.unpack_from(">BI", d, o); o += 5
            self.arcs.append([struct.unpack_from(">IHH", d, o + 8 * k) for k in range(na)]); o += 8 * na
            self.final.append(bool(f))

    def epsilon_cycle(self):
        """A state that can come back to itself reading nothing, or None."""
        eps = [[dst for dst, i, _o in a if i == 0] for a in self.arcs]
        color = [0] * len(eps)
        for start in range(len(eps)):
            if color[start]:
                continue
            stack = [(start, iter(eps[start]))]
            color[start] = 1
            while stack:
                s, it = stack[-1]
                nxt = next(it, None)
                if nxt is None:
                    color[s] = 2; stack.pop()
                elif color[nxt] == 1:
                    return nxt
                elif color[nxt] == 0:
                    color[nxt] = 1; stack.append((nxt, iter(eps[nxt])))
        return None

    def apply(self, symbols, limit=10000):
        """Every output (a tuple of symbols) for the input symbols."""
        out, seen = set(), set()
        todo = [(0, 0, ())]
        while todo:
            s, pos, o = todo.pop()
            if (s, pos, o) in seen or len(seen) > limit:
                continue
            seen.add((s, pos, o))
            if pos == len(symbols) and self.final[s]:
                out.add(o)
            want = self.code.get(symbols[pos]) if pos < len(symbols) else None
            for dst, i, osym in self.arcs[s]:
                emit = o + ((self.sym[osym],) if osym > 1 else (symbols[pos],) if osym == 1 and i == 1 else ())
                if i == 0:
                    todo.append((dst, pos, emit))
                elif pos < len(symbols) and (i == want or (i == 1 and want is None)):
                    todo.append((dst, pos + 1, emit))
        return out

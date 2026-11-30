#!/usr/bin/env python3
import sys
xs=[int(t) for t in sys.stdin.readline().split()]
print(" ".join(map(str,sorted(xs))))

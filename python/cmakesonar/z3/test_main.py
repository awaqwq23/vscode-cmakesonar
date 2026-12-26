from z3 import *
from fixedpointAnalyzer import FixedpointAnalysis

if __name__ == "__main__":
    solver = FixedpointAnalysis()
    solver.fp.query(BoolVal(True))
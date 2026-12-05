import sys, pathlib

mid1_root = pathlib.Path(__file__).resolve().parent
project_root = mid1_root.parent
sys.path.insert(0, str(project_root))
sys.path.insert(1, str(mid1_root))

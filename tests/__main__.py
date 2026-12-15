"""python -m tests: run every check (no data, key or network needed)."""
from tests import test_core, test_datagov

for mod in (test_core,):
    for name, fn in vars(mod).items():
        if name.startswith("test_"):
            fn()
            print("ok", name)
test_datagov.main()

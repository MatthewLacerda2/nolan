# Nolan's gates. `make gates` is what a ready pull request claims and what CI runs.
#
#   make gates                       everything, fastest-failing first
#   make test T=tests/test_cars.py   one test file
#   make gates BLENDER=/path/to/blender

BLENDER ?= blender
T ?= $(sort $(wildcard tests/test_*.py))
PY_DIRS := core families tools tests

.PHONY: help gates syntax pure contract test clean

help:
	@echo "make gates    syntax, pure, contract, test: what CI blocks on"
	@echo "make syntax   every Python file compiles"
	@echo "make pure     every family module but build.py and addon.py imports without Blender"
	@echo "make contract every family defines what tools/generate.py uses, declares none of its options and has a seed sweep"
	@echo "make test     every tests/test_*.py in headless Blender (T=<file> for one); logs in .gates/"
	@echo "make clean    remove .gates/, tests/out/ and every __pycache__ (never out/)"

gates: syntax pure contract test
	@echo "gates: all green"

syntax:
	@python3 -m compileall -q $(PY_DIRS) || { echo "syntax: a file does not compile; the lines above name it"; exit 1; }
	@echo "syntax: ok"

# Only a family's build.py (and a Blender add-on, addon.py) may import bpy: every other
# module of a family is plain Python and must import with the system's interpreter,
# where there is no bpy. A failure here means one of them started importing Blender.
pure:
	@python3 -c "import importlib, pkgutil, families; \
	fams = [m.name for m in pkgutil.iter_modules(families.__path__) if m.ispkg]; \
	names = [f'families.{f}' for f in fams] + [f'families.{f}.{m.name}' for f in fams \
	    for m in pkgutil.iter_modules(importlib.import_module(f'families.{f}').__path__) \
	    if not m.ispkg and m.name not in ('build', 'addon')]; \
	[importlib.import_module(n) for n in names]; \
	print('pure: ok (' + ', '.join(names) + ')')" \
	|| { echo "pure: a family module other than build.py or addon.py does not import without Blender; keep bpy in build.py and import it inside generate()"; exit 1; }

# The family contract (tools/contract.py): every family defines the names the tool
# uses, leaves the tool's own options (--seed, --out, --count, ...) to the tool, and has a
# seed sweep (a test_every_seed_* test in tests/test_<family>.py).
contract:
	@python3 tools/contract.py

# Blender prints thousands of lines of its own around a run, so each file's output goes
# to a log and only the result is printed. --python-exit-code makes a script that dies
# (an import error, say) fail instead of exiting 0.
test:
	@mkdir -p .gates; fail=0; \
	for t in $(T); do \
		log=.gates/$$(basename $$t .py).log; \
		if $(BLENDER) -b --factory-startup --python-exit-code 1 -P $$t > $$log 2>&1 && grep -q '^OK' $$log; then \
			echo "test: $$t ok ($$(grep '^Ran ' $$log))"; \
		else \
			echo "test: $$t FAILED; read $$log"; \
			grep -E '^(FAIL|ERROR): |^Ran |^FAILED|Error: |Traceback' $$log | head -40; \
			fail=1; \
		fi; \
	done; \
	exit $$fail

clean:
	@rm -rf .gates tests/out; find . -name __pycache__ -type d -not -path './.claude/*' -prune -exec rm -rf {} +
	@echo "clean: removed .gates/, tests/out/ and __pycache__ (out/ is left alone)"

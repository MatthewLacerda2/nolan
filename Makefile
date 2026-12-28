# Nolan's gates. `make gates` is what a ready pull request claims and what CI runs.
#
#   make gates                       everything, fastest-failing first
#   make test T=tests/test_cars.py        one Blender test file
#   make test-pure T=tests/pure_cars.py   one test file that needs no Blender
#   make gates PART=2/8                   the second of eight parts: every test is in one of them
#   make gates BLENDER=/path/to/blender PYTHON=/path/to/python

BLENDER ?= blender
# Test files run at once. Two, no more: the render tests share one GPU and the time budgets
# must hold beside another coder's work. (test_repeat.py and test_generate.py start two
# Blenders of their own for a few seconds; those render nothing.)
JOBS ?= 2
PURE_JOBS ?= 4
# The gates outside Blender run on CI's Python version, stated once, in .python-version (the
# workflow reads it too): what a newer Python lets through fails here and not only on CI.
# A machine without it runs its python3, and `make python` says so.
PY_VERSION := $(shell cat .python-version)
ifndef PYTHON
PYTHON := $(shell python$(PY_VERSION) -c "" 2>/dev/null && echo python$(PY_VERSION) || echo python3)
endif
# Which part of the tests to run, all by default; tools/run_tests.py says how a file is cut. Only the
# command line sets it: one left in the environment would make `make gates` a part of itself.
PART := 1/1
export BLENDER PYTHON PART
PY_DIRS := core families tools tests

.PHONY: help gates python syntax pure contract test-pure test samples seconds coder clean

help:
	@echo "make gates    syntax, pure, contract, test-pure, test: what CI blocks on (PART=2/8 for a part of the tests, as CI runs them)"
	@echo "make python   which Python the gates outside Blender run on"
	@echo "make syntax   every Python file compiles"
	@echo "make pure     every family module but build.py and addon.py imports without Blender"
	@echo "make contract every family defines what tools/generate.py uses, declares none of its options, lists its kinds, validates each kind by its defaults without Blender and has a seed sweep, and one of its levels of detail if it makes them; no test leaves a temp folder; only core/streams.py uses random"
	@echo "make test-pure every tests/pure_*.py in plain Python, no Blender (T=<file> for one); logs in .gates/"
	@echo "make test     every tests/test_*.py in headless Blender (T=<file> for one); logs in .gates/"
	@echo "make samples  the pictures the operator judges the families by, into out/samples (FAMILY=<name> for one, TO=<folder>)"
	@echo "make seconds  renews tests/seconds.txt, by which CI's parts share the tests, from CI's logs (RUN=\"<id> <id>\" for those runs)"
	@echo "make coder    start the cloud coder of ISSUE=<n> on its newest brief (ARGS=--dry-run prints it only)"
	@echo "make clean    remove .gates/, tests/out/ and every __pycache__ (never out/)"

gates: syntax pure contract test-pure test
	@echo "gates: all green$(if $(filter-out 1/1,$(PART)), in part $(PART))"

python:
	@$(PYTHON) -c "import sys; have = '%d.%d' % sys.version_info[:2]; \
	print('python: ' + sys.version.split()[0] + ' ($(PYTHON))' + ('' if have == '$(PY_VERSION)' else \
	    '; CI runs $(PY_VERSION) (.python-version) and may fail what passes here: put python$(PY_VERSION) on PATH'))"

syntax: python
	@$(PYTHON) -m compileall -q $(PY_DIRS) || { echo "syntax: a file does not compile; the lines above name it"; exit 1; }
	@echo "syntax: ok"

# Only a family's build.py (and a Blender add-on, addon.py) may import bpy: every other
# module of a family is plain Python and must import with a plain interpreter,
# where there is no bpy. A failure here means one of them started importing Blender.
pure: python
	@$(PYTHON) -c "import importlib, pkgutil, families; \
	names = [m.name for m in pkgutil.walk_packages(families.__path__, 'families.') \
	    if m.name.rpartition('.')[2] not in ('build', 'addon')]; \
	[importlib.import_module(n) for n in names]; \
	print('pure: ok (' + ', '.join(names) + ')')" \
	|| { echo "pure: a family module other than build.py or addon.py does not import without Blender; keep bpy in build.py and import it inside generate()"; exit 1; }

# The family contract (tools/contract.py): every family defines the names the tool
# uses, leaves the tool's own options (--seed, --out, --count, ...) to the tool, lists its kinds, validates each
# kind by its defaults without Blender, and has a seed sweep (a test_every_seed_* test in
# tests/pure_<family>.py), and one of its levels of detail if it makes them. No test file makes a temp folder that it leaves behind (tests/temp.py).
contract: python
	@$(PYTHON) tools/contract.py

# tools/run_test.sh runs one test file, its name choosing the interpreter (pure_*
# $(PYTHON), test_* headless Blender), and fails when the file does. xargs starts
# the next file as one ends, runs them all and fails if any did.
test-pure: T ?= $(sort $(wildcard tests/pure_*.py))
test-pure: python
	@printf '%s\n' $(T) | xargs -n 1 -P $(PURE_JOBS) sh tools/run_test.sh

test: T ?= $(sort $(wildcard tests/test_*.py))
test:
	@printf '%s\n' $(T) | xargs -n 1 -P $(JOBS) sh tools/run_test.sh

# At most 4 pictures of 6 assets of each family, in a flat folder (tools/samples.py).
samples: python
	@$(PYTHON) tools/samples.py $(if $(FAMILY),--family "$(FAMILY)") $(if $(TO),--to "$(TO)")

# What each test takes in CI, by which its parts are dealt out (tools/run_tests.py); by hand, when they
# end far apart. It reads GitHub, so no gate runs it.
seconds: python
	@$(PYTHON) tools/test_seconds.py $(RUN)

# A cloud session that writes the branch of one issue (tools/cloud/launch.py says how).
coder: python
	@$(if $(ISSUE),,echo "coder: which issue? make coder ISSUE=88"; exit 1;) $(PYTHON) tools/cloud/launch.py $(ISSUE) $(ARGS)

clean:
	@rm -rf .gates tests/out; find . -name __pycache__ -type d -not -path './.claude/*' -prune -exec rm -rf {} +
	@echo "clean: removed .gates/, tests/out/ and __pycache__ (out/ is left alone)"

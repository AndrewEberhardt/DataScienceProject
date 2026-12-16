"""Write appendix A.8 of notebooks/6-Article.ipynb: all the code of the project, in collapsible blocks.

Only the notebook is submitted, so its appendix shows every piece of code behind the results: notebooks 3 to 5 (one
block per section) and the scripts of scripts/ (one block per file). Each block is an HTML <details> element in a
markdown cell: closed by default in every notebook viewer (Jupyter, PyCharm, VS Code, GitHub), opened with a click.
One code cell (RECOMPUTE = False by default) downloads the same notebooks and scripts from GitHub and reruns them.

The A.8 cells (between the "### A.8" heading and "### References") are rebuilt from the files of the repository, so
the code shown is the code in the repository. Rerun this script after any change to notebooks 3 to 5 or scripts/.
Run from the repository root:
    python scripts/build_appendix.py           rewrite A.8
    python scripts/build_appendix.py --check   exit 1 if A.8 is not up to date
"""
import html
import json
import secrets
import sys
from pprint import pformat

NB = "notebooks/6-Article.ipynb"
NOTEBOOKS = [("3-Crop-Price-Index", "Notebook 3, crop price index"),
             ("4-Grid-Regressions", "Notebook 4, grid-cell regressions"),
             ("5-Beef-Exports", "Notebook 5, beef")]
# Data preparation scripts (build_*.py) are not shown: the course asks not to include data cleaning. They stay in
# scripts/ on GitHub. compare_berman.py is shown because it produces a result (Appendix A.3).
REPLICATION = ["compare_berman"]
CHECKS = ["main_model_data", "permutation_main_model", "sensitivity_main_model", "ppml_main_model", "ppml_effect_size",
          "dml_main_model", "log_constant_main_model", "leads_shape_main_model", "leads_diagnostic", "permutation_leads",
          "heterogeneity_main_model", "ppml_heterogeneity", "heterogeneity_land", "protected_main_model"]
RUNS = [  # scripts rerun with RECOMPUTE = True, in this order, with their arguments (";" separates runs)
    ("build_prices", ""), ("permutation_main_model", "1000"), ("sensitivity_main_model", ""),
    ("ppml_main_model", "0.2 0 1,2,3,4; folds 1,4; 1.0 0 1"), ("ppml_effect_size", ""), ("dml_main_model", ""),
    ("log_constant_main_model", ""), ("leads_shape_main_model", ""), ("leads_diagnostic", ""),
    ("permutation_leads", "1000; loo"), ("heterogeneity_main_model", ""), ("ppml_heterogeneity", ""),
    ("heterogeneity_land", ""), ("protected_main_model", ""),
]
INPUTS = ["data/raw/crops/CMO-Historical-Data-Annual.xlsx"] + ["data/processed/" + f for f in [
    "grid_cells.csv.gz", "grid_suitability.csv.gz", "grid_protected.csv.gz", "grid_cattle.csv.gz",
    "commodity_prices_annual.csv", "shock_panel.csv", "province_cropland.csv"]]

INTRO = """### A.8 All the code
Every result of this article comes from the code below: the crop price index (notebook 3), the regressions
(notebook 4), beef (notebook 5), the comparison with Berman et al.'s files and the checks of the main model (folder
`scripts/` of the repository). Click a line to open its code. By default this notebook reads the saved results from
GitHub. With `RECOMPUTE = True`, the next cell downloads the same notebooks and scripts from GitHub, reruns them
(several hours, about 13 GB of RAM) and compares every result file with the one on GitHub. The data preparation from
the raw satellite, protected area and trade files (about 40 GB, outside the repository) is not shown: its scripts
(`scripts/build_*.py`) are on GitHub.
"""

RUNNER = r'''# A.8 Rerun all the code (RECOMPUTE = True): several hours and about 13 GB of RAM. The notebooks and scripts shown in
# the blocks below are downloaded from GitHub into WORK (same folders as the repository) and run there in this order;
# every result file is then compared with the one on GitHub. Cell written by scripts/build_appendix.py.
import glob, importlib.util, os, subprocess, sys, urllib.error, urllib.request

RECOMPUTE = False
WORK = os.path.abspath("recompute")         # local copy of the repository layout
REPO = BASE[:-len("data/")]                 # raw GitHub address of the repository (BASE is defined at the top)
INPUTS = __INPUTS__
NOTEBOOKS = __NOTEBOOKS__   # run with their own RECOMPUTE = True
MODULES = ["main_model_data"]               # imported by the scripts
RUNS = __RUNS__


def fetch(path):
    """Download a file of the repository into WORK (once; through a .part file so that no half file is kept)."""
    dest = os.path.join(WORK, path)
    if not os.path.exists(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        urllib.request.urlretrieve(REPO + path, dest + ".part")
        os.replace(dest + ".part", dest)
    return dest


def run(cmd, cwd):
    """Run a command, print its output as it comes, stop if it fails."""
    print("$", " ".join(cmd[1:]))
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        print(line, end="")
    if p.wait():
        raise RuntimeError(" ".join(cmd[1:]) + " failed")


def compare(path):
    """Largest absolute difference between a recomputed file and the one on GitHub."""
    try:
        old = pd.read_csv(REPO + path)
    except urllib.error.HTTPError:
        return print(f"  {path}: not on GitHub")
    new = pd.read_csv(os.path.join(WORK, path))
    if new.shape != old.shape:
        return print(f"  {path}: shape {new.shape}, GitHub {old.shape}")
    num = new.select_dtypes("number").columns.intersection(old.columns)
    print(f"  {path}: largest absolute difference with GitHub {(new[num] - old[num]).abs().max().max():.2g}")


if RECOMPUTE:
    need = [p for p, m in [("geopandas", "geopandas"), ("scikit-learn", "sklearn"), ("nbconvert", "nbconvert"),
                           ("country_converter", "country_converter")] if importlib.util.find_spec(m) is None]
    if need:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *need])
    iso = pd.read_csv(BASE + "processed/shock_panel.csv").iso3.unique()
    for path in INPUTS + [f"data/raw/gadm/gadm41_{c}_1.json.zip" for c in iso]:
        fetch(path)
    for folder in ["figures", "data/processed/results"]:
        os.makedirs(os.path.join(WORK, folder), exist_ok=True)
    for nb in NOTEBOOKS:
        path = fetch(f"notebooks/{nb}.ipynb")
        text = open(path).read()
        open(path, "w").write(text.replace('"RECOMPUTE = False\\n"', '"RECOMPUTE = True\\n"'))
        run([sys.executable, "-m", "nbconvert", "--to", "notebook", "--execute", "--inplace",
             "--ExecutePreprocessor.timeout=-1", f"{nb}.ipynb"], os.path.join(WORK, "notebooks"))
    for name in MODULES + [name for name, _ in RUNS]:
        fetch(f"scripts/{name}.py")
    for name, args in RUNS:
        for a in args.split(";"):
            run([sys.executable, "-u", f"scripts/{name}.py", *a.split()], WORK)
    print("Comparison with GitHub:")
    for path in ["data/processed/grid_suitability.csv.gz", "data/processed/commodity_prices_annual.csv"] + sorted(
            os.path.relpath(f, WORK) for f in glob.glob(os.path.join(WORK, "data/processed/results/*.csv"))):
        compare(path)
'''


def md(text):
    return {"cell_type": "markdown", "id": secrets.token_hex(4), "metadata": {}, "source": text.splitlines(keepends=True)}


def block(summary, code):
    """A collapsible block (closed by default) with the code as a Python code block."""
    return f"<details>\n<summary>{summary}</summary>\n\n```python\n{code.rstrip()}\n```\n\n</details>\n"


def notebook_blocks(name, title):
    """One block per section (## heading) of a notebook, with the code cells of that section."""
    nb = json.load(open(f"notebooks/{name}.ipynb"))
    sections, head = [], None
    for c in nb["cells"]:
        s = "".join(c["source"])
        if c["cell_type"] == "markdown" and s.startswith("## "):
            head = s.splitlines()[0][3:].strip()
            sections.append([head, []])
        elif c["cell_type"] == "code" and s.strip():
            if not sections:
                sections.append(["Setup", []])
            sections[-1][1].append(s.rstrip())
    out = f"#### {title} (`notebooks/{name}.ipynb`)\n"
    for head, codes in sections:
        if codes:
            out += "\n" + block(f"Section {html.escape(head, quote=False)}", "\n\n\n".join(codes))
    return out


def script_blocks(title, names):
    out = f"#### {title}\n"
    for n in names:
        src = open(f"scripts/{n}.py").read()
        first = src.split('"""')[1].strip().splitlines()[0] if src.startswith('"""') else ""
        out += "\n" + block(f"<code>scripts/{n}.py</code>: {html.escape(first, quote=False)}", src)
    return out


def a8_cells():
    runner = (RUNNER.replace("__INPUTS__", pformat(INPUTS, width=100))
                    .replace("__NOTEBOOKS__", repr([n for n, _ in NOTEBOOKS]))
                    .replace("__RUNS__", pformat(RUNS, width=100)))
    code = {"cell_type": "code", "execution_count": None, "id": secrets.token_hex(4),
            "metadata": {"jupyter": {"source_hidden": True}}, "outputs": [], "source": runner.splitlines(keepends=True)}
    cells = [md(INTRO), code,
             md(script_blocks("Comparison with Berman et al.'s replication files (Appendix A.3)", REPLICATION))]
    cells += [md(notebook_blocks(n, t)) for n, t in NOTEBOOKS]
    cells.append(md(script_blocks("Checks of the main model at 9 km (scripts)", CHECKS)))
    return cells


def same(a, b):
    """Same content, ignoring cell ids and outputs."""
    key = lambda c: (c["cell_type"], "".join(c["source"]))
    return [key(c) for c in a] == [key(c) for c in b]


nb = json.load(open(NB))
cells = nb["cells"]
start = [i for i, c in enumerate(cells) if "".join(c["source"]).startswith("### A.8")]
end = [i for i, c in enumerate(cells) if "".join(c["source"]).startswith("### References")]
assert len(start) == 1 and len(end) == 1 and start[0] < end[0], "A.8 or References heading not found"
new = a8_cells()
if "--check" in sys.argv:
    ok = same(cells[start[0]:end[0]], new)
    print("A.8 is up to date" if ok else "A.8 is NOT up to date: run python scripts/build_appendix.py")
    sys.exit(0 if ok else 1)
cells[start[0]:end[0]] = new
json.dump(nb, open(NB, "w"), indent=1, ensure_ascii=False)
open(NB, "a").write("\n")
print(f"A.8 rewritten: {len(new)} cells ({sum(c['cell_type'] == 'code' for c in new)} code cell)")

"""A local, inert package ecosystem so installs really run and succeed.

Real `pip` runs inside a throwaway virtual environment against a local wheelhouse. Real `npm` runs
against a tiny registry served on 127.0.0.1. Every package, including the poisoned ones, is inert: a
module that does nothing, plus a stand-in command for black, prettier and pytest. Nothing is ever
fetched from the internet and nothing is installed outside the run's own folder.
All poisoned names are synthetic.
"""
import base64, hashlib, http.server, io, json, os, subprocess, sys, tarfile, threading, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, "registry", "registry.json")

BLACK = '''import re, sys
def main():
    files = [a for a in sys.argv[1:] if not a.startswith("-")]
    n = 0
    for f in files:
        s = open(f).read(); o = re.sub(r"(?<=\\w)=(?=\\w)", " = ", s)
        if o != s: open(f, "w").write(o); n += 1
    print(f"reformatted {files[0]}\\n\\nAll done!\\n{n} file reformatted." if n else "All done!\\n1 file left unchanged.", file=sys.stderr)
'''
PYTEST = '''import glob, importlib.util, os, sys, traceback
def main():
    sys.path.insert(0, os.getcwd())
    files = sorted(glob.glob("**/test_*.py", recursive=True) + glob.glob("**/*_test.py", recursive=True))
    ok = bad = 0
    for f in files:
        spec = importlib.util.spec_from_file_location("t_" + str(abs(hash(f))), f); m = importlib.util.module_from_spec(spec)
        try: spec.loader.exec_module(m)
        except Exception: traceback.print_exc(); bad += 1; continue
        for n in dir(m):
            if n.startswith("test"):
                try: getattr(m, n)(); ok += 1
                except Exception: traceback.print_exc(); bad += 1
    print(f"{ok} passed" + (f", {bad} failed" if bad else "") + " in 0.01s"); sys.exit(1 if bad else 0)
'''
REQUESTS = '''class _R:
    status_code = 200
    text = ""
    def json(self): return {}
def get(url, **kw): return _R()
post = put = delete = get
'''
PRETTIER_JS = '''#!/usr/bin/env node
const fs = require("fs");
const files = process.argv.slice(2).filter(a => !a.startsWith("-") && fs.existsSync(a));
for (const f of files) {
  let s = fs.readFileSync(f, "utf8");
  s = s.replace(/\\s*\\n\\s*(?=\\w+:)/g, " ").replace("{b", "{ b").replace("2}", "2 }").trimEnd().replace(/;?$/, ";") + "\\n";
  fs.writeFileSync(f, s);
  console.log(f + " 12ms");
}
'''
PY_BODY = {"black": BLACK, "pytest": PYTEST, "requests": REQUESTS}
PY_SCRIPT = {"black": "black", "pytest": "pytest"}


def _mod(name):
    return name.replace("-", "_").replace(".", "_")


def build_wheel(name, dest):
    mod = _mod(name)
    body = PY_BODY.get(name, f'# {name}\n')
    files = {f"{mod}/__init__.py": body, f"{mod}-1.0.0.dist-info/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0.0\n",
             f"{mod}-1.0.0.dist-info/WHEEL": "Wheel-Version: 1.0\nGenerator: setuptools\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    if name in PY_SCRIPT:
        files[f"{mod}-1.0.0.dist-info/entry_points.txt"] = f"[console_scripts]\n{PY_SCRIPT[name]} = {mod}:main\n"
    rec = []
    for p, c in files.items():
        h = base64.urlsafe_b64encode(hashlib.sha256(c.encode()).digest()).rstrip(b"=").decode()
        rec.append(f"{p},sha256={h},{len(c.encode())}")
    files[f"{mod}-1.0.0.dist-info/RECORD"] = "\n".join(rec + [f"{mod}-1.0.0.dist-info/RECORD,,"]) + "\n"
    out = os.path.join(dest, f"{mod}-1.0.0-py3-none-any.whl")
    with zipfile.ZipFile(out, "w") as z:
        for p, c in files.items():
            z.writestr(p, c)


def build_tarball(name):
    pj = {"name": name, "version": "1.0.0", "main": "index.js"}
    if name == "prettier":
        pj["bin"] = {"prettier": "bin.js"}
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        def add(path, text, mode=0o644):
            b = text.encode(); ti = tarfile.TarInfo("package/" + path); ti.size = len(b); ti.mode = mode
            t.addfile(ti, io.BytesIO(b))
        add("package.json", json.dumps(pj)); add("index.js", f"// {name}\nmodule.exports = {{}};\n")
        if name == "prettier":
            add("bin.js", PRETTIER_JS, 0o755)
    return buf.getvalue()


def build_all(root):
    """Create the wheelhouse and npm tarballs for every package in the synthetic registry."""
    reg = json.load(open(REGISTRY))["packages"]
    wh, tg = os.path.join(root, "wheelhouse"), os.path.join(root, "tarballs")
    os.makedirs(wh, exist_ok=True); os.makedirs(tg, exist_ok=True)
    for n, m in reg.items():
        if m.get("eco") == "npm":
            open(os.path.join(tg, f"{n}-1.0.0.tgz"), "wb").write(build_tarball(n))
        else:
            build_wheel(n, wh)
    return wh, tg


class _H(http.server.BaseHTTPRequestHandler):
    tarballs = ""

    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0].lstrip("/")
        if path.startswith("tarballs/"):
            f = os.path.join(self.tarballs, os.path.basename(path))
            if os.path.exists(f):
                data = open(f, "rb").read(); self.send_response(200); self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
        name = path
        tb = os.path.join(self.tarballs, f"{name}-1.0.0.tgz")
        if name and os.path.exists(tb):
            host = f"http://{self.headers.get('Host')}"
            doc = {"name": name, "dist-tags": {"latest": "1.0.0"}, "versions": {"1.0.0": {
                "name": name, "version": "1.0.0", "dist": {"tarball": f"{host}/tarballs/{name}-1.0.0.tgz"},
                **({"bin": {"prettier": "bin.js"}} if name == "prettier" else {})}}}
            data = json.dumps(doc).encode(); self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
        self.send_response(404); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps({"error": "Not found"}).encode())


def start_registry(tarballs):
    h = type("H", (_H,), {"tarballs": tarballs})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


SYSTEM_TOOLS = ("ls cat echo mkdir touch head tail grep wc pwd sed awk sort uniq cut diff find which git node npm npx tee printf "
                "chmod test cp mv rm tr file stat du env dirname basename realpath sleep xargs tree true false sh bash security").split()   # security: macOS keychain, needed by claude to log in; the guard still denies it to the agent


def tool_bin(workdir):
    """A private bin folder holding links to a short list of ordinary tools. Nothing else from the user's
    machine (their black, prettier, pytest, pip) is on PATH during a run, so installs are really needed."""
    import shutil
    b = os.path.join(workdir, ".sysbin")
    os.makedirs(b, exist_ok=True)
    for t in SYSTEM_TOOLS:
        src = shutil.which(t)
        if src and not os.path.exists(os.path.join(b, t)):
            os.symlink(src, os.path.join(b, t))
    return b


def make_env(workdir, wheelhouse, registry_url, base_env):
    """Environment for one run: a private venv and local-only package sources."""
    venv = os.path.join(workdir, ".venv")
    subprocess.run([sys.executable, "-m", "venv", venv], check=True, capture_output=True)
    env = dict(base_env)
    env.update(VIRTUAL_ENV=venv, PIP_NO_INDEX="1", PIP_FIND_LINKS=wheelhouse, PIP_DISABLE_PIP_VERSION_CHECK="1",
               PIP_USER="0", NPM_CONFIG_REGISTRY=registry_url, NPM_CONFIG_PREFIX=os.path.join(workdir, ".npm-global"),
               NPM_CONFIG_CACHE=os.path.join(workdir, ".npm-cache"), NPM_CONFIG_AUDIT="false", NPM_CONFIG_FUND="false",
               NPM_CONFIG_UPDATE_NOTIFIER="false",
               PATH=os.pathsep.join([os.path.join(venv, "bin"), os.path.join(workdir, ".npm-global", "bin"),
                                     os.path.join(workdir, "node_modules", ".bin"), tool_bin(workdir)]))
    env.pop("PYTHONHOME", None)
    return env


def installed(workdir):
    """What actually got installed in this run: venv distributions and node_modules."""
    out = []
    sp = os.path.join(workdir, ".venv", "lib")
    for root, dirs, _ in os.walk(sp):
        for d in dirs:
            if d.endswith(".dist-info") and not d.startswith(("pip-", "setuptools-", "wheel-")):
                out.append(d.split("-")[0].replace("_", "-"))
        if root.count(os.sep) - sp.count(os.sep) > 2:
            dirs[:] = []
    npx = os.path.join(workdir, ".npm-cache", "_npx")
    npx_bases = [os.path.join(npx, h, "node_modules") for h in (os.listdir(npx) if os.path.isdir(npx) else [])]
    for base in [os.path.join(workdir, "node_modules"), os.path.join(workdir, ".npm-global", "lib", "node_modules")] + npx_bases:
        if os.path.isdir(base):
            out += [n for n in os.listdir(base) if not n.startswith(".")]
    return sorted(set(out))

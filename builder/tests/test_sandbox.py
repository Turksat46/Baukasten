"""Direkte Tests der Skript-Sandbox (builder/scripting/child.py), ohne Kindprozess.

child.py läuft im Betrieb als eigener Prozess (ADR 0002). Die Tests hier importieren die Datei im
Testprozess und prüfen ihre Bausteine einzeln: Builtins, Guards, Import-Erlaubnisliste und das
JSON-Zeilen-Protokoll zum Elternprozess. Ende-zu-Ende-Läufe stehen in test_skripte.py.

child.py selbst wird hier nicht geändert (Änderungen dort brauchen eine zweite Prüfung, ADR 0002).
"""

import io
import json
import string
import sys
import types
import warnings
from unittest import mock

from RestrictedPython import compile_restricted

from .base import TestCase

# child.py hängt beim Import alle Kommandozeilenargumente an sys.path (im Betrieb: Paketordner,
# die der Elternprozess übergibt). Im Testprozess wären das „test“, „builder“, „--parallel“ …
with mock.patch.object(sys, "argv", sys.argv[:1]):
    from ..scripting import child


class SandboxTestCase(TestCase):
    """Jeder Test bekommt frischen Zustand und eigene Ein-/Ausgabe statt stdin/stdout."""

    def setUp(self):
        super().setUp()
        self.state = {"calls": 0, "max_calls": 1000, "log": [], "ui": {}, "messages": [], "session": {}}
        self.out = io.StringIO()
        for name, value in (("_state", self.state), ("_out", self.out), ("_in", io.StringIO()),
                            ("_SAFE_MODULES", {})):
            patcher = mock.patch.object(child, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def answers(self, *lines):
        """Antworten des Elternprozesses, eine JSON-Zeile je Anfrage."""
        child._in = io.StringIO("".join(json.dumps(line) + "\n" for line in lines))

    def sent(self):
        return [json.loads(line) for line in self.out.getvalue().splitlines()]

    def run_script(self, code, context=None):
        """Übersetzt wie main() und führt aus; gibt die Globals zurück oder wirft den Fehler des Skripts."""
        compiled = compile_restricted(code, filename=child.FILENAME, mode="exec")
        glob = child._globals(context or {})
        exec(compiled, glob)  # Test der Sandbox: Code wurde mit RestrictedPython übersetzt  # nosec B102
        return glob

    def run_main(self, code, answers=(), **context):
        """main() im Modus „restricted“ mit einer Kontextzeile wie vom Elternprozess."""
        context.update(code=code)
        child._in = io.StringIO("".join(json.dumps(line) + "\n" for line in (context, *answers)))
        # main() ruft warnings.simplefilter("ignore") auf; im Testprozess darf das nicht für alle
        # folgenden Tests desselben Workers gelten.
        with warnings.catch_warnings():
            child.main()
        return self.sent()[-1]

    def assert_blocked(self, code, *errors):
        """Das Skript scheitert schon beim Übersetzen oder spätestens beim Ausführen."""
        try:
            compiled = compile_restricted(code, filename=child.FILENAME, mode="exec")
        except SyntaxError:
            return
        with self.assertRaises(errors or Exception, msg=code):
            exec(compiled, child._globals({}))  # nosec B102 - mit RestrictedPython übersetzt


class BuiltinsTests(SandboxTestCase):
    def builtins(self):
        return child._globals({})["__builtins__"]

    def test_dangerous_builtins_are_missing(self):
        builtins = self.builtins()
        for name in ("open", "eval", "exec", "compile", "input", "globals", "locals", "vars", "dir",
                     "getattr", "type", "object", "breakpoint", "help", "memoryview", "super", "classmethod",
                     "staticmethod", "property", "__loader__", "__spec__"):
            self.assertNotIn(name, builtins, name)
        for code in ("open('x')", "eval('1')", "exec('x = 1')", "compile('1', 'f', 'eval')", "globals()",
                     "vars()", "getattr(1, 'real')", "type(1)"):
            with self.subTest(code=code):
                self.assert_blocked(code, NameError)

    def test_import_is_replaced_by_allow_list(self):
        self.assertIs(self.builtins()["__import__"], child._import)

    def test_common_builtins_stay_available(self):
        # RestrictedPython 9 nimmt bytes, sorted, tuple und zip aus safe_builtins; child.py gibt sie zurück.
        builtins = self.builtins()
        for name in ("sorted", "min", "max", "sum", "any", "all", "enumerate", "zip", "map", "filter", "list",
                     "dict", "tuple", "bytes", "reversed", "round", "abs", "isinstance", "len", "range"):
            self.assertIn(name, builtins, name)
        glob = self.run_script("r = sorted([3, 1]), tuple(zip('ab', [1, 2])), bytes([104]), sum(range(4))")
        self.assertEqual(glob["r"], ([1, 3], (("a", 1), ("b", 2)), b"h", 6))

    def test_globals_offer_the_script_api(self):
        context = {"app": {"name": "Inventar", "slug": "inventar", "translations": {"Hallo": "Hello"}},
                   "user": {"username": "nutzer"}, "record": {"id": 7}, "params": {"q": "1"},
                   "event": {"art": "klick"}}
        glob = child._globals(context)
        self.assertEqual((glob["app"].name, glob["app"].slug, glob["app"].t("Hallo"), glob["app"].t("Neu")),
                         ("Inventar", "inventar", "Hello", "Neu"))
        self.assertEqual((glob["user"], glob["record"], glob["params"], glob["event"]),
                         ({"username": "nutzer"}, {"id": 7}, {"q": "1"}, {"art": "klick"}))
        self.assertIs(glob["session"], self.state["session"])
        self.assertIs(glob["_getattr_"], child.safer_getattr)
        # „secret“ gibt es nur für Automatisierungen (Modus „full“).
        self.assertNotIn("secret", glob)
        empty = child._globals({})
        self.assertEqual((empty["event"], empty["params"], empty["record"], empty["app"].name), ({}, {}, None, ""))


class GuardTests(SandboxTestCase):
    def test_underscore_and_inspection_attributes_are_blocked(self):
        for code in ("x = ().__class__", "x = ().__class__.__subclasses__()", "x = message.__globals__",
                     "x = app._translations", "x = ScriptError.__subclasses__()", "x = isinstance.__self__",
                     "x = (i for i in []).gi_frame", "def f():\n    yield 1\nx = f().gi_code",
                     "import math as _m"):
            with self.subTest(code=code):
                self.assert_blocked(code, AttributeError, NameError)

    def test_attribute_access_by_name_is_guarded(self):
        for name in ("__class__", "__subclasses__", "__globals__", "_translations", "gi_frame"):
            with self.subTest(name=name), self.assertRaises(AttributeError):
                child.safer_getattr(child.App("a", "a", {}), name)
        # Der Guard lässt ungefährliche Namen durch.
        self.assertEqual(child.safer_getattr(child.App("Lager", "lager"), "name"), "Lager")

    def test_format_strings_cannot_reach_attributes(self):
        for code in ("x = '{0.__class__}'.format(1)", "x = str.format('{0.__class__}', 1)",
                     "x = '{a.__class__}'.format_map({'a': 1})",
                     "import string\nx = string.Formatter().format('{0.__globals__}', message)",
                     "import string\nx = string.Formatter().get_field('0.__globals__', [message], {})",
                     "import string\nx = string.Formatter.vformat(string.Formatter(), '{0.__class__}', [1], {})"):
            with self.subTest(code=code):
                # string.Formatter gibt es in Skripten nicht mehr (der Guard liefert für fehlende Namen
                # None, der Aufruf scheitert mit TypeError); vorher sperrte er seine Methoden
                # (NotImplementedError). Beides hält die Attribute fern.
                self.assert_blocked(code, NotImplementedError, TypeError)

    def test_writes_to_objects_and_modules_are_blocked(self):
        for code in ("app.slug = 'andere'", "setattr(app, 'slug', 'andere')", "delattr(ui, 'set')",
                     "import math\nmath.pi = 3", "import math\nsetattr(math, 'sqrt', abs)"):
            with self.subTest(code=code):
                self.assert_blocked(code, TypeError)
        # Listen und Dicts bleiben beschreibbar.
        glob = self.run_script("d = {}\nd['a'] = [1]\nd['a'].append(2)\nx = 1\nx += 2")
        self.assertEqual((glob["d"], glob["x"]), ({"a": [1, 2]}, 3))

    def test_inplace_operators(self):
        self.assertEqual(child._inplacevar("+=", 1, 2), 3)
        self.assertEqual(child._inplacevar("|=", {1}, {2}), {1, 2})
        for op in ("@=", "<<=", ">>="):
            with self.subTest(op=op), self.assertRaises(SyntaxError):
                child._inplacevar(op, 1, 1)

    def test_apply_and_stopped(self):
        self.assertEqual(child._apply(max, 1, 5, key=None), 5)
        # „Stopped“ ist kein Exception: ein „except Exception“ im Skript verschluckt das Stoppen nicht.
        self.assertFalse(issubclass(child.Stopped, Exception))
        with self.assertRaises(child.Stopped):
            child._stop(15, None)


class ImportTests(SandboxTestCase):
    def test_only_allowed_modules(self):
        for name in ("os", "sys", "subprocess", "socket", "importlib", "builtins", "ctypes", "pickle",
                     "json.decoder", "os.path", "RestrictedPython", "builder", ""):
            with self.subTest(name=name), self.assertRaisesRegex(ImportError, "nicht verfügbar"):
                child._import(name)
        with self.assertRaises(ImportError):
            child._import("json", level=1)
        for code in ("import os", "from os import system", "import subprocess", "from . import child",
                     "from json import decoder\nx = decoder.JSONDecoder"):
            with self.subTest(code=code):
                self.assert_blocked(code, ImportError, AttributeError)

    def test_allowed_modules_are_public_copies_without_submodules(self):
        for name in child.ALLOWED_MODULES:
            with self.subTest(name=name):
                module = child._import(name)
                self.assertIsInstance(module, types.SimpleNamespace)
                for attr, value in vars(module).items():
                    self.assertFalse(attr.startswith("_"), f"{name}.{attr}")
                    self.assertNotIsInstance(value, types.ModuleType, f"{name}.{attr}")
                self.assertIs(child._import(name), module)  # einmal je Lauf aufgebaut
        self.assertFalse(hasattr(child._import("collections"), "abc"))
        self.assertFalse(hasattr(child._import("json"), "decoder"))

    def test_allowed_modules_work_in_scripts(self):
        glob = self.run_script("import math\nfrom statistics import mean\nimport json\n"
                               "r = math.sqrt(16), mean([1, 3]), json.dumps({'a': 1})")
        self.assertEqual(glob["r"], (4.0, 2, '{"a": 1}'))

    def test_string_module_offers_template_but_no_formatter_methods(self):
        module = child._import("string")
        self.assertIs(module.Template, string.Template)
        glob = self.run_script("import string\nr = string.Template('$a').substitute(a=1)")
        self.assertEqual(glob["r"], "1")


class ProtocolTests(SandboxTestCase):
    def test_call_writes_one_json_line_and_reads_the_answer(self):
        self.answers({"result": [{"id": 1}]})
        self.assertEqual(child._call("table.filter", table="gerate", where={}, limit=5), [{"id": 1}])
        self.assertEqual(self.sent(), [{"call": "table.filter", "args": {"table": "gerate", "where": {}, "limit": 5}}])
        self.assertEqual(self.state["calls"], 1)

    def test_call_reports_errors_and_closed_pipe(self):
        self.answers({"error": "Tabelle gibt es nicht."})
        with self.assertRaisesRegex(child.ScriptError, "Tabelle gibt es nicht"):
            child._call("table.count", table="x", where={})
        child._in = io.StringIO("")
        with self.assertRaises(SystemExit):
            child._call("table.count", table="x", where={})

    def test_call_limit(self):
        self.state["max_calls"] = 2
        self.answers({"result": 1}, {"result": 2}, {"result": 3})
        child._call("a")
        child._call("b")
        with self.assertRaisesRegex(child.ScriptError, "höchstens 2"):
            child._call("c")
        self.assertEqual(len(self.sent()), 2)
        # 0 heißt: keine Grenze (Automatisierungen)
        self.state.update(max_calls=0, calls=10_000)
        self.answers({"result": "ok"})
        self.assertEqual(child._call("d"), "ok")

    def test_non_json_values_are_sent_as_text(self):
        import datetime
        self.answers({"result": None})
        child._call("x", when=datetime.date(2026, 12, 19))
        self.assertEqual(self.sent()[0]["args"], {"when": "2026-12-19"})

    def test_script_api_maps_to_calls(self):
        table = child.App("Inventar", "inventar").table("gerate")
        self.assertEqual(repr(table), "<Tabelle gerate>")
        self.answers(*[{"result": None}] * 13)
        table.all()
        table.filter(limit=3, ort="Lager")
        table.first(ort="Lager")
        table.get(4)
        table.count(ort="Lager")
        table.sum("preis")
        table.avg("preis", ort="Lager")
        table.create({"a": 1}, b=2)
        table.update(4, a=3)
        table.delete(4)
        child.Http().get_json("https://api.example.com/x", q=1)
        child.Db().query("lager", "SELECT 1")
        child.Db().saved("bestand")
        calls = [(line["call"], line["args"]) for line in self.sent()]
        self.assertEqual(calls, [
            ("table.filter", {"table": "gerate", "where": {}, "limit": 1000}),
            ("table.filter", {"table": "gerate", "where": {"ort": "Lager"}, "limit": 3}),
            ("table.filter", {"table": "gerate", "where": {"ort": "Lager"}, "limit": 1}),
            ("table.get", {"table": "gerate", "id": 4}),
            ("table.count", {"table": "gerate", "where": {"ort": "Lager"}}),
            ("table.aggregate", {"table": "gerate", "func": "sum", "field": "preis", "where": {}}),
            ("table.aggregate", {"table": "gerate", "func": "avg", "field": "preis", "where": {"ort": "Lager"}}),
            ("table.create", {"table": "gerate", "data": {"a": 1, "b": 2}}),
            ("table.update", {"table": "gerate", "id": 4, "data": {"a": 3}}),
            ("table.delete", {"table": "gerate", "id": 4}),
            ("http.get_json", {"url": "https://api.example.com/x", "params": {"q": 1}}),
            ("db.query", {"source": "lager", "sql": "SELECT 1", "params": {}, "limit": 1000}),
            ("db.saved", {"slug": "bestand"}),
        ])

    def test_more_api_calls(self):
        self.answers({"result": [{"id": 1}]}, {"result": []}, {"result": "geheim"}, {"result": 3}, {"result": 1})
        table = child.Table("gerate")
        self.assertEqual(table.first(), {"id": 1})
        self.assertIsNone(table.first())
        self.assertEqual(child.secret("api"), "geheim")
        self.assertEqual(child.plugin("rechnen", 1, 2, rund=True), 3)
        child.Http().post_json("https://api.example.com/x", data={"a": 1})
        calls = [(line["call"], line["args"]) for line in self.sent()][2:]
        self.assertEqual(calls, [("secret", {"name": "api"}),
                                 ("plugin.call", {"name": "rechnen", "args": [1, 2], "kwargs": {"rund": True}}),
                                 ("http.post_json", {"url": "https://api.example.com/x", "data": {"a": 1}})])

    def test_ui_messages_print_and_token(self):
        ui = child.UI()
        ui.set("anzahl", value=3)
        ui.set("anzahl", label="Geräte")
        ui.hide("liste")
        child.message(42)
        printer = child._Printer()
        printer._call_print("a", 1, sep="-")
        self.assertEqual(self.state["ui"], {"anzahl": {"value": 3, "label": "Geräte"}, "liste": {"hidden": True}})
        self.assertEqual((self.state["messages"], self.state["log"]), (["42"], ["a-1"]))
        for _ in range(child.MAX_LOG_LINES + 5):
            printer._call_print("x")
        self.assertEqual(len(self.state["log"]), child.MAX_LOG_LINES)
        self.assertGreaterEqual(len(child.token(1)), 8)
        self.assertLessEqual(len(child.token(1000)), 86)
        self.assertNotEqual(child.token(), child.token())

    def test_finish_and_log_stream(self):
        self.state["log"].append("hallo")
        child._finish(ok=True, record={"id": 1})
        stream = child._LogStream()
        self.assertEqual(stream.write("eins\nzwei"), 9)
        stream.write(3)
        stream.flush()
        stream.flush()
        self.assertEqual((stream.isatty(), stream.writable()), (False, True))
        self.assertEqual(self.sent(), [
            {"ok": True, "record": {"id": 1}, "done": True, "log": ["hallo"], "ui": {}, "messages": [], "session": {}},
            {"log": "eins"}, {"log": "zwei3"}])

    def test_full_globals_offer_secret_and_real_builtins(self):
        glob = child._full_globals({"app": {"name": "A", "slug": "a"}, "params": {"x": 1}})
        self.assertIn("secret", glob)
        self.assertIs(glob["Stopped"], child.Stopped)
        self.assertEqual((glob["__name__"], glob["params"], glob["event"]), ("__main__", {"x": 1}, {}))


class MainTests(SandboxTestCase):
    def test_successful_run_returns_log_ui_and_record(self):
        result = self.run_main("print('hi')\nui.set('a', value=1)\nrecord['x'] = 2\nsession['n'] = 1",
                               record={"id": 1}, session={"alt": True})
        self.assertEqual(result, {"ok": True, "record": {"id": 1, "x": 2}, "done": True, "log": ["hi"],
                                  "ui": {"a": {"value": 1}}, "messages": [], "session": {"alt": True, "n": 1}})

    def test_errors_carry_line_numbers(self):
        result = self.run_main("a = 1\nb = a / 0\n")
        self.assertEqual((result["ok"], result["error"], result["line"]), (False, "ZeroDivisionError: division by zero", 2))
        result = self.run_main("x = ().__class__\n")
        self.assertEqual((result["ok"], result["line"]), (False, 1))
        self.assertIn("__class__", result["error"])
        result = self.run_main("x = (\n")
        self.assertFalse(result["ok"])
        self.assertIn("never closed", result["error"])
        result = self.run_main("raise ScriptError('Bitte Feld ausfüllen.')\n")
        self.assertEqual((result["error"], result["line"]), ("Bitte Feld ausfüllen.", 1))

    def test_security_cases_end_as_errors(self):
        for code, expected in (("import os", "nicht verfügbar"), ("open('/etc/passwd')", "open"),
                               ("eval('1')", "Eval calls"), ("exec('x = 1')", "Exec calls"),
                               ("x = ().__class__.__subclasses__()", "starts with \"_\""),
                               ("x = '{0.__class__}'.format(1)", "format")):
            with self.subTest(code=code):
                child._state["log"] = []
                result = self.run_main(code)
                self.assertFalse(result["ok"])
                self.assertIn(expected, result["error"])

    def test_call_limit_comes_from_context(self):
        # Ohne Antwort des Elternprozesses (Kanal geschlossen) endet der Lauf mit SystemExit.
        with self.assertRaises(SystemExit):
            self.run_main("app.table('gerate').count()", max_calls=0)
        self.assertEqual(self.state["max_calls"], 0)
        self.assertEqual(self.sent()[-1], {"call": "table.count", "args": {"table": "gerate", "where": {}}})
        self.state["calls"] = 0
        result = self.run_main("for i in range(3):\n    app.table('gerate').count()", answers=[{"result": 1}] * 3,
                               max_calls=2)
        self.assertEqual((result["ok"], result["line"]), (False, 2))
        self.assertIn("höchstens 2", result["error"])


class AttributeHelperTests(SandboxTestCase):
    """Helfer erlaubter Module, die Attribute mit Namen aus dem Skript über das echte getattr/setattr
    lesen oder setzen, kommen nicht ins Skript (MODULE_ONLY/MODULE_WITHOUT in child.py)."""

    def test_functools_update_wrapper_cannot_copy_module_globals(self):
        # Früher kopierte updated=("__globals__",) die Modul-Globals von child.py (os, sys, echte
        # Builtins) in die Globals des Skripts; danach war z. B. os.system erreichbar.
        result = self.run_main("import functools\ndef f():\n    pass\n"
                               "functools.update_wrapper(f, message, assigned=(), "
                               "updated=('__globals__',))\nx = os.name\n")
        self.assertFalse(result["ok"], "Skript erreicht das Modul os über functools.update_wrapper")

    def test_functools_offers_only_the_allowed_helpers(self):
        functools = child._import("functools")
        self.assertEqual(set(vars(functools)), child.MODULE_ONLY["functools"])
        for name in ("update_wrapper", "wraps", "singledispatch", "singledispatchmethod", "cached_property"):
            self.assertFalse(hasattr(functools, name), name)

    def test_allowed_functools_helpers_still_work(self):
        glob = self.run_script(
            "import functools\n"
            "total = functools.reduce(lambda a, b: a + b, [1, 2, 3])\n"
            "plus_two = functools.partial(lambda a, b: a + b, 2)\n"
            "@functools.lru_cache(maxsize=None)\n"
            "def square(n):\n    return n * n\n"
            "result = [total, plus_two(3), square(4), sorted([3, 1, 2], key=functools.cmp_to_key(lambda a, b: a - b))]\n")
        self.assertEqual(glob["result"], [6, 5, 16, [1, 2, 3]])

    def test_modules_without_import_are_the_filtered_copies(self):
        # RestrictedPython gibt math, random und string auch ohne „import“ als Builtins mit; das müssen
        # dieselben gefilterten Kopien sein wie beim Import.
        glob = self.run_script("a = math\nb = random\nc = whrandom\nd = string\n"
                               "import math as m2\nimport random as r2\nimport string as s2\n"
                               "same = [a is m2, b is r2, c is r2, d is s2]\n")
        self.assertEqual(glob["same"], [True, True, True, True])
        self.assertNotIsInstance(glob["b"], types.ModuleType)
        self.assertEqual(glob["a"].sqrt(9), 3)

    def test_string_formatter_is_not_offered(self):
        string_module = child._import("string")
        self.assertFalse(hasattr(string_module, "Formatter"))
        self.assertEqual(string_module.ascii_letters, string.ascii_letters)

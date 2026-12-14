import unittest
from textwrap import dedent

from jinja_imports.analyze import OTHER, TOP_LEVEL, TYPE_ONLY, cyclic_components, module_imports


class ImportAnalysisTest(unittest.TestCase):
    def test_import_forms_and_contexts(self):
        source = dedent("""\
            import typing as t
            from typing import TYPE_CHECKING as checking
            from . import nodes
            import jinja2.utils as helpers
            from jinja2.runtime import Context
            import unrelated
            if t.TYPE_CHECKING:
                from .environment import Environment
            else:
                from .lexer import TokenStream
            if checking:
                from jinja2.compiler import CodeGenerator
            if unrelated.TYPE_CHECKING:
                from .parser import Parser
            def lazy():
                from .visitor import NodeVisitor
            try:
                from .optimizer import Optimizer
            except ImportError:
                pass
            if t.TYPE_CHECKING:
                from . import utils
            """)
        module = "jinja2.example"
        path = "src/jinja2/example.py"
        modules = {
            "jinja2." + name for name in (
                "example", "nodes", "utils", "runtime", "environment", "lexer",
                "compiler", "parser", "visitor", "optimizer",
            )
        }
        imports = module_imports(module, path, source, modules)
        self.assertEqual(
            [(item.line, item.target, item.context) for item in imports],
            [
                (3, "jinja2.nodes", TOP_LEVEL),
                (4, "jinja2.utils", TOP_LEVEL),
                (5, "jinja2.runtime", TOP_LEVEL),
                (8, "jinja2.environment", TYPE_ONLY),
                (10, "jinja2.lexer", OTHER),
                (12, "jinja2.compiler", TYPE_ONLY),
                (14, "jinja2.parser", OTHER),
                (16, "jinja2.visitor", OTHER),
                (18, "jinja2.optimizer", OTHER),
                (22, "jinja2.utils", TYPE_ONLY),
            ],
        )
        self.assertTrue(all((item.source, item.path) == (module, path) for item in imports))

    def test_relative_imports_from_subpackage_initializer(self):
        source = dedent("""\
            from . import helper, helper as alias
            from ..runtime import Context
            from . import local_value
            from ...elsewhere import unrelated
            """)
        modules = {"jinja2", "jinja2.sub", "jinja2.sub.helper", "jinja2.runtime"}
        imports = module_imports("jinja2.sub", "src/jinja2/sub/__init__.py", source, modules)
        self.assertEqual(
            [(item.line, item.target) for item in imports],
            [(1, "jinja2.sub.helper"), (2, "jinja2.runtime")],
        )

    def test_cycles_keep_separate_components_and_self_loops(self):
        modules = {"a", "b", "c", "d", "e", "f"}
        edges = {("a", "b"), ("b", "a"), ("b", "c"), ("c", "d"), ("d", "c"), ("e", "e")}
        self.assertEqual(cyclic_components(modules, edges), [["a", "b"], ["c", "d"], ["e"]])
        self.assertEqual(cyclic_components(modules, {("a", "b"), ("b", "c")}), [])


if __name__ == "__main__":
    unittest.main()

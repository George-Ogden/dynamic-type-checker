# Modified from https://github.com/agronholm/typeguard/blob/main/src/typeguard/_importhook.py.
from __future__ import annotations

import ast
from collections.abc import Buffer, Sequence
from importlib.abc import MetaPathFinder
from importlib.machinery import ModuleSpec, SourceFileLoader
import importlib.metadata
from importlib.util import decode_source
import inspect
import os
import sys
import types
from types import CodeType
from typing import cast

MODULE_NAME = "dynamic_type_checker"
UNCHECKED_MODULE_NAMES = (
    MODULE_NAME,
    *sys.builtin_module_names,
    *importlib.metadata.packages_distributions(),
)


class DynamicTypeCheckerRewriter(ast.NodeTransformer):
    def visit_Module(self, node: ast.Module) -> ast.Module:
        idx = 0
        if node.body:
            first = node.body[0]
            if isinstance(first, ast.ImportFrom) and first.module == "__future__":
                idx = 1
        node.body.insert(idx, ast.Import([ast.alias(MODULE_NAME)]))
        return cast(ast.Module, self.generic_visit(node))

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        node.decorator_list.append(ast.Attribute(ast.Name(MODULE_NAME), "type_check"))
        return cast(ast.FunctionDef, self.generic_visit(node))


class DynamicTypeCheckingLoader(SourceFileLoader):
    @staticmethod
    def source_to_code(
        data: Buffer | str | ast.Module | ast.Expression | ast.Interactive,
        path: Buffer | str | os.PathLike[str] = "<string>",
        fullname: str | None = None,
        *,
        _optimize: int = -1,
    ) -> CodeType:
        filename = path if isinstance(path, (str, os.PathLike)) else os.fsdecode(bytes(path))

        if isinstance(data, (ast.Module, ast.Expression, ast.Interactive)):
            module = data
        else:
            source = data if isinstance(data, str) else decode_source(data)
            module = (
                ast.parse(source, filename, "exec", module=fullname)  # mypy: ignore[call-overload]
                if sys.version_info >= (3, 15)
                else ast.parse(source, filename, "exec")
            )

        transformer = DynamicTypeCheckerRewriter()
        tree = transformer.visit(module)
        ast.fix_missing_locations(tree)
        if sys.version_info >= (3, 15):
            return compile(tree, filename, "exec", 0, dont_inherit=True, module=fullname)
        return compile(tree, filename, "exec", 0, dont_inherit=True)

    def get_code(self, fullname: str) -> CodeType | None:
        path = self.get_filename(fullname)
        return self.source_to_code(self.get_data(path), path, fullname)


class DynamicTypeCheckingFinder(MetaPathFinder):
    def __init__(self, original_pathfinder: MetaPathFinder) -> None:
        self._original_pathfinder = original_pathfinder

    def find_spec(
        self, fullname: str, path: Sequence[str] | None, target: types.ModuleType | None = None
    ) -> ModuleSpec | None:
        if not self.ignore_module(fullname):
            spec = self._original_pathfinder.find_spec(fullname, path, target)
            if spec is not None and isinstance(spec.loader, SourceFileLoader):
                loader = DynamicTypeCheckingLoader(spec.loader.name, spec.loader.path)
                spec.loader = loader
                return spec

        return None

    def ignore_module(self, fullname: str) -> bool:
        module_name, *_ = fullname.split(".", maxsplit=1)
        return module_name in UNCHECKED_MODULE_NAMES


def install_import_hook() -> None:
    for finder in sys.meta_path:
        if (
            inspect.isclass(finder)
            and finder.__name__ == "PathFinder"  # mypy: ignore[unreachable]
            and hasattr(finder, "find_spec")
        ):
            break  # mypy: ignore[unreachable]
    else:
        raise RuntimeError("Cannot find a PathFinder in sys.meta_path")

    hook = DynamicTypeCheckingFinder(  # mypy: ignore[unreachable]
        finder  # ty: ignore[invalid-argument-type]
    )
    sys.meta_path.insert(0, hook)

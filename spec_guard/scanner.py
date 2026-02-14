"""
scanner.py - Scan FastAPI code to extract routes and validations
"""

import ast
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class CodeScanner:
    """Scan FastAPI Python code to extract route handlers"""

    def __init__(self):
        self.tree = None
        self.source = None

    def scan(self, code_path: str) -> Dict[str, Any]:
        """Scan FastAPI code file and extract routes"""
        code_file = Path(code_path)

        if not code_file.exists():
            raise FileNotFoundError(f"Code file not found: {code_path}")

        # Read source code
        with open(code_file, "r") as f:
            self.source = f.read()

        # Parse into AST
        self.tree = ast.parse(self.source)

        # Extract routes
        routes = self._extract_routes()

        return {"routes": routes, "file_path": str(code_file)}

    def _extract_routes(self) -> List[Dict[str, Any]]:
        """Extract all FastAPI route handlers"""
        routes = []

        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                route = self._extract_route_handler(node)
                if route:
                    routes.append(route)

        return routes

    def _extract_route_handler(
        self, func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef]
    ) -> Optional[Dict]:
        """Extract route information from a function with @app decorator"""

        for decorator in func_node.decorator_list:
            # Check if it's a call like @app.get("/path")
            if isinstance(decorator, ast.Call) and isinstance(
                decorator.func, ast.Attribute
            ):
                # Check if it's app.get, app.post, etc.
                if (
                    isinstance(decorator.func.value, ast.Name)
                    and decorator.func.value.id == "app"
                ):
                    method = decorator.func.attr.upper()

                    if method not in ["GET", "POST", "PUT", "PATCH", "DELETE"]:
                        continue

                    # Extract path
                    path = None
                    if decorator.args:
                        if isinstance(decorator.args[0], ast.Constant):
                            path = decorator.args[0].value

                    # Extract status_code from decorator keywords
                    response_status = None
                    for kw in decorator.keywords:
                        if kw.arg == "status_code" and isinstance(
                            kw.value, ast.Constant
                        ):
                            response_status = kw.value.value

                    return {
                        "method": method,
                        "path": path,
                        "function_name": func_node.name,
                        "parameters": self._extract_function_params(func_node),
                        "analysis": self._analyze_route_body(func_node),
                        "decorator_status_code": response_status,
                    }

        return None

    def _analyze_route_body(
        self, func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef]
    ) -> Dict[str, Any]:
        """Analyze the route function body"""

        analysis = {
            "has_validation": False,
            "validations": [],
            "response_status": None,
            "has_error_handling": False,
            "error_statuses": [],
        }

        for node in ast.walk(func_node):
            # Detect HTTPException
            if isinstance(node, ast.Raise):
                if isinstance(node.exc, ast.Call):
                    if (
                        isinstance(node.exc.func, ast.Name)
                        and node.exc.func.id == "HTTPException"
                    ):
                        analysis["has_error_handling"] = True

                        for kw in node.exc.keywords:
                            if kw.arg == "status_code" and isinstance(
                                kw.value, ast.Constant
                            ):
                                status = kw.value.value
                                analysis["error_statuses"].append(status)

            # Detect manual status return
            if isinstance(node, ast.Return):
                if isinstance(node.value, ast.Call):
                    if (
                        isinstance(node.value.func, ast.Name)
                        and node.value.func.id == "Response"
                    ):
                        for kw in node.value.keywords:
                            if kw.arg == "status_code":
                                analysis["response_status"] = ast.unparse(kw.value)

            # Detect simple enum checks like: if x in [...]
            if isinstance(node, ast.Compare):
                if isinstance(node.ops[0], ast.In):
                    analysis["has_validation"] = True
                    analysis["validations"].append("enum_check")

        return analysis

    def _extract_function_params(
        self, func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef]
    ) -> List[Dict]:
        """Extract function parameters and their types/defaults"""

        params = []

        args = func_node.args.args
        defaults = func_node.args.defaults

        # Match defaults to args
        default_offset = len(args) - len(defaults)

        for i, arg in enumerate(args):
            param_info = {
                "name": arg.arg,
                "type": None,
                "default": None,
                "validations": [],
            }

            # Extract type annotation
            if arg.annotation:
                if isinstance(arg.annotation, ast.Name):
                    param_info["type"] = arg.annotation.id
                elif isinstance(arg.annotation, ast.Subscript):
                    param_info["type"] = ast.unparse(arg.annotation)

            # Extract default value
            if i >= default_offset:
                default_node = defaults[i - default_offset]
                param_info["default"] = ast.unparse(default_node)

                # Detect Query / Path validations
                if isinstance(default_node, ast.Call):
                    if isinstance(default_node.func, ast.Name):
                        if default_node.func.id in ["Query", "Path", "Body"]:
                            for kw in default_node.keywords:
                                param_info["validations"].append(
                                    {"type": kw.arg, "value": ast.unparse(kw.value)}
                                )

            params.append(param_info)

        return params

    def _get_function_source(
        self, func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef]
    ) -> str:
        """Get the source code of a function"""
        return ast.get_source_segment(self.source, func_node)

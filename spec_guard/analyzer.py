"""
analyzer.py - Detect drift between OpenAPI spec and FastAPI implementation
"""

from typing import Any, Dict, List, Optional


class DriftAnalyzer:
    """Analyze drift between spec and implementation"""

    def analyze(self, spec: Dict, implementation: Dict) -> Dict[str, Any]:
        """Compare spec endpoints vs implementation routes"""
        drifts = []

        # 1. Find missing endpoints (in spec but not in code)
        drifts.extend(
            self._find_missing_endpoints(spec["endpoints"], implementation["routes"])
        )

        # 2. Find undocumented endpoints (in code but not in spec)
        drifts.extend(
            self._find_undocumented_endpoints(
                spec["endpoints"], implementation["routes"]
            )
        )

        # 3. For each matching endpoint, find validation drift
        for endpoint in spec["endpoints"]:
            route = self._find_matching_route(endpoint, implementation["routes"])
            if route:
                drifts.extend(self._analyze_endpoint_drift(endpoint, route))

        # Calculate compliance score
        compliance = self._calculate_compliance(spec, drifts)

        # Generate summary
        summary = {
            "total_endpoints": len(spec["endpoints"]),
            "implemented": len(implementation["routes"]),
            "issues": len(drifts),
            "critical": len([d for d in drifts if d["severity"] == "critical"]),
            "warnings": len([d for d in drifts if d["severity"] == "warning"]),
        }

        return {"drifts": drifts, "compliance": compliance, "summary": summary}

    def _find_missing_endpoints(self, spec_endpoints: List, routes: List) -> List[Dict]:
        """Find endpoints in spec that are missing in implementation"""
        drifts = []

        for endpoint in spec_endpoints:
            route = self._find_matching_route(endpoint, routes)
            if not route:
                drifts.append(
                    {
                        "type": "missing_endpoint",
                        "severity": "critical",
                        "endpoint": f"{endpoint['method']} {endpoint['path']}",
                        "message": f"Endpoint defined in spec but not implemented",
                        "expected": endpoint,
                        "actual": None,
                    }
                )

        return drifts

    def _find_undocumented_endpoints(
        self, spec_endpoints: List, routes: List
    ) -> List[Dict]:
        """Find routes in code that aren't in the spec"""
        drifts = []

        for route in routes:
            matching = False
            for endpoint in spec_endpoints:
                if self._paths_match(
                    endpoint["path"], route.get("path", "")
                ) and endpoint["method"] == route.get("method", ""):
                    matching = True
                    break

            if not matching:
                drifts.append(
                    {
                        "type": "undocumented_endpoint",
                        "severity": "warning",
                        "endpoint": f"{route.get('method', 'UNKNOWN')} {route.get('path', 'unknown')}",
                        "message": f"Endpoint exists in code but not documented in spec",
                        "expected": None,
                        "actual": route,
                    }
                )

        return drifts

    def _analyze_endpoint_drift(self, endpoint: Dict, route: Dict) -> List[Dict]:
        """Compare a spec endpoint vs its implementation"""
        drifts = []

        # Check 1: Parameter validation drift
        drifts.extend(self._check_parameter_drift(endpoint, route))

        # Check 2: Response status code drift
        drifts.extend(self._check_status_code_drift(endpoint, route))

        # Check 3: Error handling drift
        drifts.extend(self._check_error_handling_drift(endpoint, route))

        # Check 4: Request body validation drift
        drifts.extend(self._check_request_body_drift(endpoint, route))

        return drifts

    def _check_parameter_drift(self, endpoint: Dict, route: Dict) -> List[Dict]:
        """Check if all parameter validations from spec exist in code"""
        drifts = []

        validations = endpoint.get("validations") or []

        # Get validations from spec
        for validation in validations:
            # Check required parameter validation
            if validation["type"] == "required_param":
                param_name = validation["param"]
                param_in = validation["param_in"]

                # Check if parameter exists in route and is required
                has_validation = False
                route_params = route.get("parameters") or []
                for param in route_params:
                    if param["name"] == param_name:
                        # Check if it's required (no Optional, has no default, or uses Query(...))
                        if param.get("default") and "..." in str(
                            param.get("default", "")
                        ):
                            has_validation = True
                        elif param.get("type") and "Optional" not in str(
                            param.get("type", "")
                        ):
                            has_validation = True

                if not has_validation:
                    drifts.append(
                        {
                            "type": "missing_validation",
                            "severity": "critical",
                            "endpoint": f"{endpoint['method']} {endpoint['path']}",
                            "message": f"Missing validation for required {param_in} parameter: {param_name}",
                            "expected": validation,
                            "actual": {"has_validation": False},
                        }
                    )

            # Check enum validation
            elif validation["type"] == "param_enum":
                param_name = validation["param"]
                enum_values = validation["values"]

                has_enum = False
                # Check route parameters for enum
                route_params = route.get("parameters") or []
                for param in route_params:
                    if param["name"] == param_name:
                        # Check if type is an Enum or has validation
                        if "Enum" in str(param.get("type", "")):
                            has_enum = True
                        # Check validations in param
                        for val in param.get("validations", []):
                            if "enum" in str(val).lower():
                                has_enum = True

                # Also check function body for enum checks
                analysis = route.get("analysis", {})
                if "enum_check" in analysis.get("validations", []):
                    has_enum = True

                if not has_enum:
                    drifts.append(
                        {
                            "type": "missing_enum_validation",
                            "severity": "warning",
                            "endpoint": f"{endpoint['method']} {endpoint['path']}",
                            "message": f"Missing enum validation for parameter: {param_name} (allowed: {', '.join(map(str, enum_values))})",
                            "expected": validation,
                            "actual": {"has_enum": False},
                        }
                    )

            # Check pattern validation
            elif validation["type"] == "param_pattern":
                param_name = validation["param"]
                pattern = validation["pattern"]

                has_pattern = False
                route_params = route.get("parameters") or []
                for param in route_params:
                    if param["name"] == param_name:
                        for val in param.get("validations", []):
                            if (
                                val.get("type") == "regex"
                                or "pattern" in str(val).lower()
                            ):
                                has_pattern = True

                if not has_pattern:
                    drifts.append(
                        {
                            "type": "missing_pattern_validation",
                            "severity": "warning",
                            "endpoint": f"{endpoint['method']} {endpoint['path']}",
                            "message": f"Missing pattern validation for parameter: {param_name} (pattern: {pattern})",
                            "expected": validation,
                            "actual": {"has_pattern": False},
                        }
                    )

            # Check range validation
            elif validation["type"] == "param_range":
                param_name = validation["param"]
                minimum = validation.get("minimum")
                maximum = validation.get("maximum")

                has_range = False
                route_params = route.get("parameters") or []
                for param in route_params:
                    if param["name"] == param_name:
                        for val in param.get("validations", []):
                            if val.get("type") in [
                                "ge",
                                "le",
                                "gt",
                                "lt",
                                "min",
                                "max",
                            ]:
                                has_range = True

                if not has_range:
                    drifts.append(
                        {
                            "type": "missing_range_validation",
                            "severity": "warning",
                            "endpoint": f"{endpoint['method']} {endpoint['path']}",
                            "message": f"Missing range validation for parameter: {param_name} (min: {minimum}, max: {maximum})",
                            "expected": validation,
                            "actual": {"has_range": False},
                        }
                    )

        return drifts

    def _check_status_code_drift(self, endpoint: Dict, route: Dict) -> List[Dict]:
        """Check if route returns correct status codes"""
        drifts = []

        method = endpoint["method"]
        responses = endpoint.get("responses", {})

        # Check for specific status codes based on method
        if method == "POST" and "201" in responses:
            # POST should return 201
            decorator_status = route.get("decorator_status_code")
            analysis = route.get("analysis", {})
            actual_status = decorator_status or analysis.get("response_status")

            if actual_status != 201 and str(actual_status) != "201":
                drifts.append(
                    {
                        "type": "wrong_status_code",
                        "severity": "warning",
                        "endpoint": f"{endpoint['method']} {endpoint['path']}",
                        "message": f"Should return 201 for successful POST, currently returns {actual_status or 200}",
                        "expected": 201,
                        "actual": actual_status or 200,
                    }
                )

        elif method == "DELETE" and "204" in responses:
            # DELETE should return 204
            decorator_status = route.get("decorator_status_code")
            analysis = route.get("analysis", {})
            actual_status = decorator_status or analysis.get("response_status")

            if actual_status != 204 and str(actual_status) != "204":
                drifts.append(
                    {
                        "type": "wrong_status_code",
                        "severity": "warning",
                        "endpoint": f"{endpoint['method']} {endpoint['path']}",
                        "message": f"Should return 204 for successful DELETE, currently returns {actual_status or 200}",
                        "expected": 204,
                        "actual": actual_status or 200,
                    }
                )

        return drifts

    def _check_error_handling_drift(self, endpoint: Dict, route: Dict) -> List[Dict]:
        """Check if route handles expected error cases"""
        drifts = []

        responses = endpoint.get("responses", {})
        analysis = route.get("analysis", {})
        error_statuses = analysis.get("error_statuses", [])

        # Check for 404 handling
        if "404" in responses:
            has_404 = 404 in error_statuses or "404" in str(error_statuses)

            if not has_404 and not analysis.get("has_error_handling"):
                drifts.append(
                    {
                        "type": "missing_error_handling",
                        "severity": "warning",
                        "endpoint": f"{endpoint['method']} {endpoint['path']}",
                        "message": f"Missing 404 error handling for resource not found",
                        "expected": {"status": 404},
                        "actual": {"has_error_handling": False},
                    }
                )

        # Check for 400 handling
        if "400" in responses:
            has_400 = 400 in error_statuses or "400" in str(error_statuses)

            if not has_400:
                drifts.append(
                    {
                        "type": "missing_error_handling",
                        "severity": "warning",
                        "endpoint": f"{endpoint['method']} {endpoint['path']}",
                        "message": f"Missing 400 error handling for invalid input",
                        "expected": {"status": 400},
                        "actual": {"has_error_handling": False},
                    }
                )

        return drifts

    def _check_request_body_drift(self, endpoint: Dict, route: Dict) -> List[Dict]:
        """Check request body validation drift"""
        drifts = []

        # Check validations from spec
        for validation in endpoint.get("validations", []):
            # Check required body fields
            if validation["type"] == "required_body_field":
                field = validation["field"]

                # For now, we assume Pydantic handles this
                # But we could check if the Pydantic model has it as required
                # This is a simplified check
                pass

            # Check body enum validation
            elif validation["type"] == "body_enum":
                field = validation["field"]
                values = validation["values"]

                # Check if there's enum validation in the function body
                analysis = route.get("analysis", {})
                if not analysis.get("has_validation"):
                    drifts.append(
                        {
                            "type": "missing_enum_validation",
                            "severity": "warning",
                            "endpoint": f"{endpoint['method']} {endpoint['path']}",
                            "message": f"Missing enum validation for request body field: {field} (allowed: {', '.join(map(str, values))})",
                            "expected": validation,
                            "actual": {"has_enum": False},
                        }
                    )

        return drifts

    def _find_matching_route(self, endpoint: Dict, routes: List) -> Optional[Dict]:
        """Find route that matches the endpoint"""
        for route in routes:
            if self._paths_match(endpoint["path"], route.get("path", "")) and endpoint[
                "method"
            ] == route.get("method", ""):
                return route
        return None

    def _paths_match(self, spec_path: str, code_path: str) -> bool:
        """Check if paths match (handling different param syntax)"""
        # OpenAPI uses {param} while FastAPI also uses {param}
        # So they should match directly
        return spec_path == code_path

    def _calculate_compliance(self, spec: Dict, drifts: List) -> int:
        """Calculate compliance percentage"""
        total_endpoints = len(spec["endpoints"])
        if total_endpoints == 0:
            return 100

        # Estimate expected checks per endpoint
        expected_checks = total_endpoints * 5
        issues = len(drifts)

        # Weight critical issues more
        critical_issues = len([d for d in drifts if d["severity"] == "critical"])
        weighted_issues = issues + (critical_issues * 1)  # Critical counts 2x

        compliance = max(0, int(100 - (weighted_issues / expected_checks * 100)))
        return compliance

"""
parser.py - Parse OpenAPI specifications and extract endpoint details

YOUR TASKS:
1. Implement _extract_validations() to pull out ALL validation rules
2. Add support for resolving $ref references properly
3. Handle nested schemas in request/response bodies
4. Extract security requirements if present
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


class SpecParser:
    """Parse OpenAPI 3.0 specifications"""

    def __init__(self):
        self.spec = None
        self.schemas = {}

    def parse(self, spec_path: str) -> Dict[str, Any]:
        """
        Parse OpenAPI spec file and extract structured endpoint information

        Args:
            spec_path: Path to OpenAPI YAML/JSON file

        Returns:
            Dict with 'endpoints', 'schemas', 'info'
        """
        spec_file = Path(spec_path)

        if not spec_file.exists():
            raise FileNotFoundError(f"Spec file not found: {spec_path}")

        # Load YAML
        with open(spec_file, "r") as f:
            self.spec = yaml.safe_load(f)

        # Extract components/schemas
        self.schemas = self.spec.get("components", {}).get("schemas", {})

        # Parse all endpoints
        endpoints = self._parse_endpoints()

        return {
            "endpoints": endpoints,
            "schemas": self.schemas,
            "info": self.spec.get("info", {}),
        }

    def _parse_endpoints(self) -> List[Dict[str, Any]]:
        """Extract all endpoints from paths"""
        endpoints = []

        for path, path_item in self.spec.get("paths", {}).items():
            for method in ["get", "post", "put", "patch", "delete"]:
                if method in path_item:
                    operation = path_item[method]
                    endpoints.append(self._parse_operation(path, method, operation))

        return endpoints

    def _parse_operation(
        self, path: str, method: str, operation: Dict
    ) -> Dict[str, Any]:
        """
        Parse a single operation (endpoint)
        """
        return {
            "path": path,
            "method": method.upper(),
            "operation_id": operation.get("operationId"),
            "summary": operation.get("summary"),
            "parameters": self._extract_parameters(operation, path),
            "request_body": self._extract_request_body(operation),
            "responses": self._extract_responses(operation),
            "validations": self._extract_validations(operation, path),
            "security": operation.get("security", self.spec.get("security", [])),
        }

    def _extract_parameters(self, operation: Dict, path: str) -> List[Dict]:
        """
        Extract parameters from operation

        TODO: Handle parameter references and merge with path-level params
        """
        params = []

        for param in operation.get("parameters", []):
            # TODO: Handle $ref parameters
            params.append(
                {
                    "name": param.get("name"),
                    "in": param.get("in"),  # query, path, header, cookie
                    "required": param.get("required", False),
                    "schema": param.get("schema", {}),
                    "type": param.get("schema", {}).get("type"),
                    "format": param.get("schema", {}).get("format"),
                    "pattern": param.get("schema", {}).get("pattern"),
                    "minimum": param.get("schema", {}).get("minimum"),
                    "maximum": param.get("schema", {}).get("maximum"),
                    "enum": param.get("schema", {}).get("enum"),
                }
            )

        return params

    def _extract_request_body(self, operation: Dict) -> Optional[Dict]:
        """
        Extract request body schema
        - Extract content type (application/json)
        - Resolve schema $ref if present
        - Extract required fields
        - Extract field validations (type, enum, min/max, etc.)
        """
        request_body = operation.get("requestBody")
        if not request_body:
            return None

        content = request_body.get("content", {})

        body_info = {"required": request_body.get("required", False), "content": {}}
        for content_type, media in content.items():
            schema = media.get("schema", {})
            resolved_schema = self._resolve_schema(schema)

            body_info["content"][content_type] = {
                "schema": resolved_schema,
                "required_fields": resolved_schema.get("required", []),
            }
        return body_info

    def _extract_responses(self, operation: Dict) -> Dict[str, Dict]:
        """
        Extract expected responses

        - Extract response schemas
        - Handle different content types
        - Track which status codes are expected
        """
        responses = {}

        for status, response in operation.get("responses", {}).items():
            content = response.get("content", {})
            schema = None

            if "application/json" in content:
                raw_schema = content["application/json"].get("schema", {})
                schema = self._resolve_schema

            responses[status] = {
                "description": response.get("description"),
                "schema": None,
            }

        return responses

    def _extract_validations(self, operation: Dict, path: str) -> List[Dict]:
        """
        Extract all validation rules from operation
        Extract validations for:
        1. Required parameters (query, path)
        2. Parameter patterns (regex)
        3. Parameter enums (allowed values)
        4. Parameter ranges (min/max)
        5. Required request body fields
        6. Request body field types
        7. Request body field enums
        8. Request body field patterns

        Return format:
        [
            {
                'type': 'required_param',
                'param': 'limit',
                'param_in': 'query'
            },
            {
                'type': 'param_enum',
                'param': 'species',
                'param_in': 'query',
                'values': ['dog', 'cat', 'bird', 'fish']
            },
            ...
        ]
        """
        validations = []
        for param in operation.get("parameters", []):
            schema = self._resolve_schema(param.get("schema", {}))

            if param.get("required"):
                validations.append(
                    {
                        "type": "required_param",
                        "param": param.get("name"),
                        "param_in": param.get("in"),
                    }
                )

            if "enum" in schema:
                validations.append(
                    {
                        "type": "param_enum",
                        "param": param.get("name"),
                        "param_in": param.get("in"),
                        "values": schema["enum"],
                    }
                )

            if "pattern" in schema:
                validations.append(
                    {
                        "type": "param_pattern",
                        "param": param.get("name"),
                        "param_in": param.get("in"),
                        "pattern": schema["pattern"],
                    }
                )

            if "minimum" in schema or "maximum" in schema:
                validations.append(
                    {
                        "type": "param_range",
                        "param": param.get("name"),
                        "param_in": param.get("in"),
                        "minimum": schema.get("minimum"),
                        "maximum": schema.get("maximum"),
                    }
                )

            # --- Request body validations ---
        request_body = self._extract_request_body(operation)

        if request_body:
            for content_type, body in request_body.get("content", {}).items():
                schema = body.get("schema", {})
                properties = schema.get("properties", {})
                required_fields = schema.get("required", [])

                for field in required_fields:
                    validations.append({"type": "required_body_field", "field": field})

                for field_name, field_schema in properties.items():
                    if "enum" in field_schema:
                        validations.append(
                            {
                                "type": "body_enum",
                                "field": field_name,
                                "values": field_schema["enum"],
                            }
                        )

                    if "pattern" in field_schema:
                        validations.append(
                            {
                                "type": "body_pattern",
                                "field": field_name,
                                "pattern": field_schema["pattern"],
                            }
                        )

                    if "minimum" in field_schema or "maximum" in field_schema:
                        validations.append(
                            {
                                "type": "body_range",
                                "field": field_name,
                                "minimum": field_schema.get("minimum"),
                                "maximum": field_schema.get("maximum"),
                            }
                        )

                    if "type" in field_schema:
                        validations.append(
                            {
                                "type": "body_type",
                                "field": field_name,
                                "field_type": field_schema["type"],
                            }
                        )

        return validations

    def _resolve_schema(self, schema: Dict) -> Dict:
        """
        Resolve $ref references in schema

        TODO: YOU NEED TO IMPLEMENT THIS!

        Example:
        Input: {'$ref': '#/components/schemas/Pet'}
        Output: {actual Pet schema from components}

        Handle:
        - Simple $ref
        - Nested $ref in properties
        - Arrays with $ref items
        """
        if not schema:
            return {}

        if "$ref" in schema:
            ref_path = schema["$ref"]
            ref_path = ref_path.replace("#/", "")
            parts = ref_path.split("/")
            resolved = self.spec
            for part in parts:
                resolved = resolved.get(part, {})
            return self._resolve_schema(resolved)
        if "properties" in schema:
            resolved_props = {}
            for name, prop_schema in schema["properties"].items():
                resolved_props[name] = self._resolve_schema(prop_schema)
            schema["properties"] = resolved_props
        if "items" in schema:
            schema["items"] = self._resolve_schema(schema["items"])
        return schema

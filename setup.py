from setuptools import setup, find_packages

setup(
    name="spec-guard",
    version="1.0.0",
    description="Ensure your API implementation matches your OpenAPI spec using AI-powered fixes",
    author="Your Name",
    packages=find_packages(),
    install_requires=[
        "fastapi>=0.104.0",
        "uvicorn>=0.24.0",
        "pydantic>=2.5.0",
        "pyyaml>=6.0.1",
        "jsonschema>=4.20.0",
        "click>=8.1.7",
        "rich>=13.7.0",
        "typer>=0.9.0",
        "requests>=2.31.0",
    ],
    entry_points={
        "console_scripts": [
            "spec-guard=spec_guard.cli:app",
        ],
    },
    python_requires=">=3.9",
)
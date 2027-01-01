"""Shared lifecycle for read-only tools. Keep FastMCP optional."""

from abc import ABC, abstractmethod
from copy import deepcopy
from typing import ClassVar

from .schema import validate_inputs


class SafeTool(ABC):
    """A deterministic, local operation on caller-supplied data.

    Implementations must never write files, call a network service, run commands,
    request approval or mutate caller data. Subclasses opt in to the MCP safety hints.
    """

    name: ClassVar[str]
    description: ClassVar[str]
    input_schema: ClassVar[dict]

    def describe(self) -> dict:
        """Give each consumer its own copy of the wire schema."""
        return {"name": self.name, "description": self.description,
                "inputSchema": deepcopy(self.input_schema)}

    def validate(self, arguments: dict) -> None:
        validate_inputs(self.name, self.input_schema, arguments)

    def invoke(self, arguments: dict) -> dict:
        """One validation path for direct Python, CLI and MCP calls."""
        self.validate(arguments)
        return self._run(arguments.copy())

    @abstractmethod
    def _run(self, arguments: dict) -> dict:
        """Process validated arguments. Treat nested objects as read-only."""

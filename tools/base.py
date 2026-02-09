# src/tools/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional, Dict
from enum import Enum


class ToolStatus(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    NOT_APPLICABLE = "not_applicable"


@dataclass
class ToolResult:
    status: ToolStatus
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class ToolError(Exception):
    """Custom exception for tool errors"""
    pass


class Tool(ABC):
    """Base class for all tools"""
    
    def __init__(self, name: str):
        self.name = name
    
    @abstractmethod
    def can_handle(self, step: Dict[str, Any]) -> bool:
        """Check if this tool can handle the given step"""
        pass
    
    @abstractmethod
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        """Execute the step using this tool"""
        pass
    
    def _success(self, message: str, data: Optional[Dict[str, Any]] = None) -> ToolResult:
        """Helper to create a success result"""
        return ToolResult(
            status=ToolStatus.SUCCESS,
            message=message,
            data=data
        )
    
    def _failure(self, message: str, error_code: Optional[str] = None) -> ToolResult:
        """Helper to create a failure result"""
        return ToolResult(
            status=ToolStatus.FAILURE,
            message=message,
            error=error_code or "UNKNOWN_ERROR"
        )
    
    def _not_applicable(self) -> ToolResult:
        """Helper to create a not applicable result"""
        return ToolResult(
            status=ToolStatus.NOT_APPLICABLE,
            message=f"Tool {self.name} cannot handle this step"
        )

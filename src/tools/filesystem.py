# src/tools/filesystem.py
import os
import json
from pathlib import Path
from typing import Dict, Any
from .base import Tool, ToolResult, ToolError, ToolStatus


class FileSystemTool(Tool):
    ALLOWED_EXTENSIONS = {'.txt', '.json', '.md', '.csv', '.log', '.py', '.js', '.html', '.css'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    
    def __init__(self, base_path: str = "./workspace"):
        super().__init__("filesystem")
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.capabilities = ["read_file", "write_file", "create_file", "list_directory"]
        self.forbidden_actions = ["delete system", "format", "rm -rf"]
        self.trigger_patterns = [
            r'\b(read|write|create|save|load|file|directory|folder|text|document)\b',
        ]
    
    def can_handle(self, step: Dict[str, Any]) -> bool:
        action = step.get('action', '').lower()
        keywords = [
            'file', 'read', 'write', 'create', 'save', 'load',
            'directory', 'folder', 'text', 'document'
        ]
        return any(keyword in action for keyword in keywords)
    
    def _validate_path(self, file_path: str) -> Path:
        full_path = (self.base_path / file_path).resolve()
        
        if not str(full_path).startswith(str(self.base_path)):
            raise ToolError("Path traversal detected: access denied")
        
        return full_path
    
    def _read_file(self, file_path: str) -> ToolResult:
        try:
            path = self._validate_path(file_path)
            
            if not path.exists():
                return self._failure(
                    f"File not found: {file_path}",
                    "FILE_NOT_FOUND"
                )
            
            if not path.is_file():
                return self._failure(
                    f"Path is not a file: {file_path}",
                    "NOT_A_FILE"
                )
            
            if path.stat().st_size > self.MAX_FILE_SIZE:
                return self._failure(
                    f"File too large (max {self.MAX_FILE_SIZE} bytes)",
                    "FILE_TOO_LARGE"
                )
            
            content = path.read_text(encoding='utf-8')
            return self._success(
                f"Successfully read {len(content)} characters from {file_path}",
                data={"content": content, "path": str(path)}
            )
        
        except ToolError as e:
            return self._failure(str(e), "SECURITY_ERROR")
        except UnicodeDecodeError:
            return self._failure(
                "File contains non-UTF-8 content",
                "ENCODING_ERROR"
            )
        except Exception as e:
            return self._failure(
                f"Failed to read file: {str(e)}",
                "READ_ERROR"
            )
    
    def _write_file(self, file_path: str, content: str, overwrite: bool = False) -> ToolResult:
        try:
            path = self._validate_path(file_path)
            
            if path.suffix not in self.ALLOWED_EXTENSIONS:
                return self._failure(
                    f"File extension {path.suffix} not allowed",
                    "EXTENSION_NOT_ALLOWED"
                )
            
            if path.exists() and not overwrite:
                return self._failure(
                    f"File already exists: {file_path}. Use overwrite=True to replace.",
                    "FILE_EXISTS"
                )
            
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8')
            
            return self._success(
                f"Successfully wrote {len(content)} characters to {file_path}",
                data={"path": str(path), "size": len(content)}
            )
        
        except ToolError as e:
            return self._failure(str(e), "SECURITY_ERROR")
        except Exception as e:
            return self._failure(
                f"Failed to write file: {str(e)}",
                "WRITE_ERROR"
            )
    
    def _list_directory(self, dir_path: str = ".") -> ToolResult:
        try:
            path = self._validate_path(dir_path)
            
            if not path.exists():
                return self._failure(
                    f"Directory not found: {dir_path}",
                    "DIR_NOT_FOUND"
                )
            
            if not path.is_dir():
                return self._failure(
                    f"Path is not a directory: {dir_path}",
                    "NOT_A_DIRECTORY"
                )
            
            items = []
            for item in path.iterdir():
                items.append({
                    "name": item.name,
                    "type": "file" if item.is_file() else "directory",
                    "size": item.stat().st_size if item.is_file() else None
                })
            
            return self._success(
                f"Listed {len(items)} items in {dir_path}",
                data={"items": items, "path": str(path)}
            )
        
        except ToolError as e:
            return self._failure(str(e), "SECURITY_ERROR")
        except Exception as e:
            return self._failure(
                f"Failed to list directory: {str(e)}",
                "LIST_ERROR"
            )
    
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        if not self.can_handle(step):
            return self._not_applicable()
        
        action = step.get('action', '').lower()
        
        # Determine operation type
        if 'read' in action or 'load' in action:
            # Extract file path from action
            # This is simplistic - in production would use NLP/parsing
            words = action.split()
            for i, word in enumerate(words):
                if word in ['file', 'from'] and i + 1 < len(words):
                    file_path = words[i + 1].strip('"\' ')
                    return self._read_file(file_path)
            
            return self._failure(
                "Could not determine file path from action",
                "PARSE_ERROR"
            )
        
        elif 'write' in action or 'create' in action or 'save' in action:
            return self._failure(
                "Write operation requires explicit content parameter",
                "MISSING_CONTENT"
            )
        
        elif 'list' in action:
            return self._list_directory()
        
        else:
            return self._failure(
                f"Unsupported filesystem operation: {action}",
                "UNSUPPORTED_OPERATION"
            )
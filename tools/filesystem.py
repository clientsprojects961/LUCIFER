# src/tools/filesystem.py (MODIFIED - better action parsing)
import os
import json
import re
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
    
    def _extract_filename(self, action: str) -> str:
        """Extract filename from action string"""
        # Look for quoted strings
        quoted = re.findall(r'["\']([^"\']+)["\']', action)
        if quoted:
            return quoted[0]
        
        # Look for patterns like "file named X" or "file called X"
        patterns = [
            r'named\s+(\S+)',
            r'called\s+(\S+)',
            r'file\s+(\S+\.\w+)',
            r'create\s+(\S+\.\w+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, action)
            if match:
                return match.group(1)
        
        # Look for anything with an extension
        words = action.split()
        for word in words:
            if '.' in word and not word.endswith('.'):
                return word
        
        return None
    
    def _extract_content(self, action: str) -> str:
        """Extract content to write from action string"""
        # Look for quoted strings
        quoted = re.findall(r'["\']([^"\']+)["\']', action)
        if len(quoted) >= 2:
            # Second quote is usually the content
            return quoted[1]
        elif len(quoted) == 1 and ('write' in action or 'content' in action):
            return quoted[0]
        
        # Look for patterns like "write X" or "content X"
        patterns = [
            r'write\s+["\']?([^"\']+?)["\']?\s*(?:to|in|into)?',
            r'content\s+["\']?([^"\']+?)["\']?',
            r'text\s+["\']?([^"\']+?)["\']?',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, action, re.IGNORECASE)
            if match:
                content = match.group(1).strip()
                # Don't return if it looks like a filename
                if not (content.endswith(('.txt', '.json', '.md', '.csv')) and ' ' not in content):
                    return content
        
        return None
    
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
    
    def _write_file(self, file_path: str, content: str, overwrite: bool = True) -> ToolResult:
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
            file_path = self._extract_filename(action)
            
            if not file_path:
                return self._failure(
                    "Could not determine file path from action",
                    "PARSE_ERROR"
                )
            
            return self._read_file(file_path)
        
        elif 'write' in action or 'create' in action or 'save' in action:
            file_path = self._extract_filename(action)
            content = self._extract_content(action)
            
            if not file_path:
                return self._failure(
                    "Could not determine file path from action",
                    "PARSE_ERROR"
                )
            
            if content is None:
                # For create without explicit content, create empty file or use default
                if 'create' in action and 'write' not in action:
                    content = ""
                else:
                    return self._failure(
                        "Could not determine content to write from action",
                        "PARSE_ERROR"
                    )
            
            return self._write_file(file_path, content)
        
        elif 'list' in action:
            return self._list_directory()
        
        else:
            return self._failure(
                f"Unsupported filesystem operation: {action}",
                "UNSUPPORTED_OPERATION"
            )
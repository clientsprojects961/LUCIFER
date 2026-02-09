# src/tools/system.py
import subprocess
import shlex
from typing import Dict, Any, List
from .base import Tool, ToolResult, ToolStatus


class SystemTool(Tool):
    ALLOWED_COMMANDS = {
        'echo', 'date', 'pwd', 'ls', 'dir', 'whoami',
        'ping', 'curl', 'wget', 'cat', 'head', 'tail'
    }
    
    BLOCKED_PATTERNS = [
        'rm', 'del', 'format', 'mkfs', 'dd',
        'chmod', 'chown', 'sudo', 'su',
        '&&', '||', ';', '|', '>', '>>', '<'
    ]
    
    def __init__(self, timeout: int = 30):
        super().__init__("system")
        self.timeout = timeout
        self.capabilities = ["execute_command", "check_system"]
        self.forbidden_actions = ["rm", "del", "format", "sudo", "su", "shutdown", "restart"]
        self.trigger_patterns = [
            r'\brun\s+command\b',
            r'\bexecute\s+command\b',
            r'\bshell\s+command\b',
            r'\bsystem\s+command\b',
        ]
    
    def can_handle(self, step: Dict[str, Any]) -> bool:
        action = step.get('action', '').lower()
        step_type = step.get('type', '').lower()
        
        keywords = [
            'command', 'execute', 'run', 'shell', 'terminal',
            'system', 'check', 'verify'
        ]
        
        return any(keyword in action for keyword in keywords) or step_type == 'system'
    
    def _validate_command(self, command: str) -> tuple[bool, str]:
        # Check for blocked patterns
        for pattern in self.BLOCKED_PATTERNS:
            if pattern in command:
                return False, f"Blocked pattern detected: {pattern}"
        
        # Extract base command
        try:
            parts = shlex.split(command)
            if not parts:
                return False, "Empty command"
            
            base_cmd = parts[0]
            
            # Check if command is in allowed list
            if base_cmd not in self.ALLOWED_COMMANDS:
                return False, f"Command '{base_cmd}' not in allowed list"
            
            return True, ""
        
        except ValueError as e:
            return False, f"Invalid command syntax: {str(e)}"
    
    def _execute_command(self, command: str) -> ToolResult:
        is_valid, error_msg = self._validate_command(command)
        
        if not is_valid:
            return self._failure(
                f"Command validation failed: {error_msg}",
                "SECURITY_VIOLATION"
            )
        
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=self.timeout
            )
            
            if result.returncode == 0:
                return self._success(
                    f"Command executed successfully: {command}",
                    data={
                        "stdout": result.stdout,
                        "stderr": result.stderr,
                        "returncode": result.returncode,
                        "command": command
                    }
                )
            else:
                return self._failure(
                    f"Command failed with exit code {result.returncode}",
                    "COMMAND_FAILED",
                )
        
        except subprocess.TimeoutExpired:
            return self._failure(
                f"Command timed out after {self.timeout} seconds",
                "TIMEOUT"
            )
        except Exception as e:
            return self._failure(
                f"Failed to execute command: {str(e)}",
                "EXECUTION_ERROR"
            )
    
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        if not self.can_handle(step):
            return self._not_applicable()
        
        action = step.get('action', '').lower()
        
        # Extract command from action
        for keyword in ['run', 'execute', 'command']:
            if keyword in action:
                parts = action.split(keyword, 1)
                if len(parts) > 1:
                    command = parts[1].strip().strip('"\' ')
                    if command:
                        return self._execute_command(command)
        
        # If no explicit command found, check if entire action is a command
        words = action.split()
        if words and words[0] in self.ALLOWED_COMMANDS:
            return self._execute_command(action)
        
        return self._failure(
            "Could not determine command from action",
            "PARSE_ERROR"
        )
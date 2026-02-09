# src/agents/executor.py (MODIFIED - add vision tool)
from typing import Dict, Any, List, Optional
from src.tools.base import Tool, ToolResult, ToolStatus
from src.tools import FileSystemTool, BrowserTool, SystemTool
from src.tools.memory import MemoryTool
from src.tools.vision import VisionTool
from src.memory.manager import MemoryManager
from src.interfaces.vision import VisionInterface


class ExecutionResult:
    def __init__(
        self,
        step: Dict[str, Any],
        tool_used: Optional[str],
        result: Optional[ToolResult],
        executable: bool,
        reason: Optional[str] = None
    ):
        self.step = step
        self.tool_used = tool_used
        self.result = result
        self.executable = executable
        self.reason = reason
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "tool_used": self.tool_used,
            "executable": self.executable,
            "status": self.result.status.value if self.result else None,
            "message": self.result.message if self.result else None,
            "data": self.result.data if self.result else None,
            "error": self.result.error if self.result else None,
            "reason": self.reason
        }


class ToolExecutor:
    def __init__(
        self, 
        workspace_path: str = "./workspace",
        memory_manager: Optional[MemoryManager] = None,
        vision_interface: Optional[VisionInterface] = None
    ):
        self.tools: List[Tool] = [
            FileSystemTool(base_path=workspace_path),
            BrowserTool(),
            SystemTool()
        ]
        
        # Add memory tool if manager provided
        if memory_manager:
            self.tools.append(MemoryTool(memory_manager))
        
        # Add vision tool if interface provided
        if vision_interface:
            self.tools.append(VisionTool(vision_interface))
        
        self.memory_manager = memory_manager
        self.vision_interface = vision_interface
    
    def _find_capable_tool(self, step: Dict[str, Any]) -> Optional[Tool]:
        for tool in self.tools:
            if tool.can_handle(step):
                return tool
        return None
    
    def _validate_step(self, step: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        required_fields = ['step', 'action', 'type']
        
        for field in required_fields:
            if field not in step:
                return False, f"Missing required field: {field}"
        
        if not isinstance(step['step'], int):
            return False, "Step number must be an integer"
        
        if not isinstance(step['action'], str) or not step['action'].strip():
            return False, "Action must be a non-empty string"
        
        valid_types = ['research', 'create', 'modify', 'analyze']
        if step['type'] not in valid_types:
            return False, f"Invalid step type: {step['type']}"
        
        return True, None
    
    def execute_step(self, step: Dict[str, Any]) -> ExecutionResult:
        # Validate step structure
        is_valid, error_msg = self._validate_step(step)
        if not is_valid:
            return ExecutionResult(
                step=step,
                tool_used=None,
                result=None,
                executable=False,
                reason=f"Step validation failed: {error_msg}"
            )
        
        # Find capable tool
        tool = self._find_capable_tool(step)
        
        if not tool:
            return ExecutionResult(
                step=step,
                tool_used=None,
                result=None,
                executable=False,
                reason="No tool available to handle this step"
            )
        
        # Execute with tool
        try:
            result = tool.execute(step)
            
            if result.status == ToolStatus.NOT_APPLICABLE:
                return ExecutionResult(
                    step=step,
                    tool_used=tool.name,
                    result=result,
                    executable=False,
                    reason=result.message
                )
            
            executable = result.status == ToolStatus.SUCCESS
            
            # Store successful executions in memory if available
            if executable and self.memory_manager and tool.name != "memory":
                self.memory_manager.store_short_term(
                    f"Executed: {step['action']} using {tool.name}",
                    metadata={
                        "tool": tool.name,
                        "step_type": step['type'],
                        "result": "success"
                    }
                )
            
            return ExecutionResult(
                step=step,
                tool_used=tool.name,
                result=result,
                executable=executable,
                reason=None if executable else result.error
            )
        
        except Exception as e:
            return ExecutionResult(
                step=step,
                tool_used=tool.name,
                result=None,
                executable=False,
                reason=f"Execution exception: {str(e)}"
            )
    
    def execute_plan(self, plan: Dict[str, Any]) -> List[ExecutionResult]:
        if 'steps' not in plan:
            raise ValueError("Plan must contain 'steps' field")
        
        # Store plan goal in memory if available
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"Started plan: {plan['goal']}",
                metadata={"type": "plan_start", "goal": plan['goal']}
            )
        
        results = []
        
        for step in plan['steps']:
            result = self.execute_step(step)
            results.append(result)
            
            # Stop on first failure
            if not result.executable or (result.result and result.result.status == ToolStatus.FAILURE):
                break
        
        # Store plan completion in memory if available
        if self.memory_manager:
            success = all(r.executable for r in results)
            self.memory_manager.store_short_term(
                f"Plan {'completed' if success else 'failed'}: {plan['goal']} ({len(results)}/{len(plan['steps'])} steps)",
                metadata={
                    "type": "plan_end",
                    "goal": plan['goal'],
                    "success": success,
                    "steps_completed": len(results)
                }
            )
        
        return results
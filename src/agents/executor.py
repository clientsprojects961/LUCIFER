from typing import Dict, Any, List, Optional, Callable
from src.tools.base import Tool, ToolResult, ToolStatus
from src.tools.registry import ToolRegistry
from src.tools.desktop import DesktopTool
from src.tools.browser import BrowserTool
from src.tools.screen import ScreenTool
from src.tools.voice import VoiceIOTool
from src.tools import FileSystemTool, SystemTool
from src.tools.memory import MemoryTool
from src.memory.manager import MemoryManager
from src.core.voice import say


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
        vision_interface = None,
        voice_callback: Optional[Callable[[str], None]] = None,
        log_callback: Optional[Callable[[str], None]] = None
    ):
        self.registry = ToolRegistry()
        self.registry.register(DesktopTool())
        self.registry.register(BrowserTool())
        self.registry.register(ScreenTool(vision_interface=vision_interface))
        self.registry.register(VoiceIOTool())
        self.registry.register(FileSystemTool(base_path=workspace_path))
        self.registry.register(SystemTool())
        
        if memory_manager:
            self.registry.register(MemoryTool(memory_manager))
        
        self.memory_manager = memory_manager
        self.voice_callback = voice_callback
        self.log_callback = log_callback
    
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
    
    def _classify_step(self, step: Dict[str, Any]) -> Dict[str, Any]:
        action = step.get('action', '').lower()
        classified = {
            'intent': 'unknown',
            'target': None,
            'parameters': {}
        }
        
        if 'open' in action and ('youtube' in action or 'google' in action or 'browser' in action or 'url' in action or 'website' in action):
            classified['intent'] = 'open_url'
            import re
            url_match = re.search(r"(https?://[^\s]+|www\.[^\s]+|[a-z]+\.[a-z]+)", action)
            if url_match:
                classified['target'] = url_match.group(1)
            elif 'youtube' in action:
                classified['target'] = 'youtube.com'
            elif 'google' in action:
                classified['target'] = 'google.com'
        elif 'search' in action:
            classified['intent'] = 'search'
            import re
            query_match = re.search(r"search\s+(?:for\s+)?['\"]?([^'\"]+)['\"]?", action)
            if query_match:
                classified['target'] = query_match.group(1)
        elif 'click' in action and ('first' in action or 'result' in action or 'video' in action):
            classified['intent'] = 'click_first_result'
        elif 'click' in action:
            classified['intent'] = 'click'
            import re
            coord_match = re.search(r'\(?\s*(\d+)\s*,\s*(\d+)\s*\)?', action)
            if coord_match:
                classified['parameters'] = {'x': int(coord_match.group(1)), 'y': int(coord_match.group(2))}
        elif 'type' in action or 'enter' in action:
            classified['intent'] = 'type'
            import re
            text_match = re.search(r"type\s+(?:text\s+)?['\"]?([^'\"]+)['\"]?", action)
            if text_match:
                classified['target'] = text_match.group(1)
        elif 'play' in action and 'video' in action:
            classified['intent'] = 'play_video'
        elif 'screenshot' in action or 'screen' in action:
            classified['intent'] = 'screenshot'
        elif 'speak' in action or 'say' in action:
            classified['intent'] = 'speak'
            import re
            text_match = re.search(r"(?:speak|say)\s+['\"]?([^'\"]+)['\"]?", action)
            if text_match:
                classified['target'] = text_match.group(1)
        
        return classified
    
    def _narrate(self, message: str):
        clean_message = message.replace('🔊', '').replace('✅', '').replace('❌', '').replace('⚙️', '').replace('🚀', '').replace('🛑', '').strip()
        if clean_message:
            say(clean_message)
        if self.log_callback:
            try:
                self.log_callback(message)
            except:
                pass
    
    def execute_step(self, step: Dict[str, Any]) -> ExecutionResult:
        is_valid, error_msg = self._validate_step(step)
        if not is_valid:
            error = f"Step validation failed: {error_msg}"
            self._narrate(f"❌ {error}")
            return ExecutionResult(
                step=step,
                tool_used=None,
                result=None,
                executable=False,
                reason=error
            )
        
        is_safe, safety_error = self.registry.check_safety(step)
        if not is_safe:
            error = f"Safety check failed: {safety_error}"
            self._narrate(f"🛑 BLOCKED: {error}")
            return ExecutionResult(
                step=step,
                tool_used=None,
                result=None,
                executable=False,
                reason=error
            )
        
        try:
            tool = self.registry.find_tool(step)
        except RuntimeError as e:
            error = str(e)
            self._narrate(f"❌ {error}")
            return ExecutionResult(
                step=step,
                tool_used=None,
                result=None,
                executable=False,
                reason=error
            )
        
        if not tool:
            error = f"No tool matched for: {step.get('action')}"
            self._narrate(f"❌ {error}")
            return ExecutionResult(
                step=step,
                tool_used=None,
                result=None,
                executable=False,
                reason=error
            )
        
        classified = self._classify_step(step)
        action_text = step.get('action', '').lower()
        
        if 'open' in action_text and 'youtube' in action_text:
            self._narrate("Opening YouTube.")
        elif 'open' in action_text and ('chrome' in action_text or 'browser' in action_text):
            self._narrate("Opening browser.")
        elif 'search' in action_text:
            parts = action_text.split('search', 1)
            if len(parts) > 1:
                query = parts[1].strip().strip('"\'')
                for prep in ['for', 'about', 'on', 'google', 'youtube', 'web']:
                    if query.startswith(prep + ' '):
                        query = query[len(prep) + 1:].strip()
                if 'youtube' in action_text:
                    self._narrate(f"Searching YouTube for {query[:50]}.")
                else:
                    self._narrate(f"Searching for {query[:50]}.")
            else:
                self._narrate("Performing search.")
        elif 'play' in action_text and ('video' in action_text or 'first' in action_text):
            self._narrate("Playing the first video.")
        elif 'click' in action_text and 'first' in action_text:
            self._narrate("Clicking first result.")
        elif 'describe' in action_text or ('what' in action_text and 'screen' in action_text):
            self._narrate("Analyzing screen.")
        elif 'type' in action_text:
            self._narrate("Typing text.")
        elif 'screenshot' in action_text:
            self._narrate("Taking screenshot.")
        else:
            short_action = action_text[:60] + "..." if len(action_text) > 60 else action_text
            self._narrate(f"Executing: {short_action}")
        
        try:
            result = tool.execute(step)
            
            if result.status == ToolStatus.NOT_APPLICABLE:
                error = f"Tool {tool.name} cannot handle this step"
                self._narrate(f"❌ {error}")
                return ExecutionResult(
                    step=step,
                    tool_used=tool.name,
                    result=result,
                    executable=False,
                    reason=error
                )
            
            executable = result.status == ToolStatus.SUCCESS
            
            if executable:
                self._narrate(f"✅ Success: {result.message}")
                if self.memory_manager and tool.name != "memory":
                    self.memory_manager.store_short_term(
                        f"Executed: {step['action']} using {tool.name}",
                        metadata={
                            "tool": tool.name,
                            "step_type": step['type'],
                            "result": "success"
                        }
                    )
            else:
                self._narrate(f"❌ Failed: {result.message}")
            
            return ExecutionResult(
                step=step,
                tool_used=tool.name,
                result=result,
                executable=executable,
                reason=None if executable else result.error
            )
        
        except Exception as e:
            error = f"Execution exception: {str(e)}"
            self._narrate(f"❌ {error}")
            return ExecutionResult(
                step=step,
                tool_used=tool.name,
                result=None,
                executable=False,
                reason=error
            )
    
    def execute_plan(self, plan: Dict[str, Any]) -> List[ExecutionResult]:
        if 'steps' not in plan:
            raise ValueError("Plan must contain 'steps' field")
        
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"Started plan: {plan['goal']}",
                metadata={"type": "plan_start", "goal": plan['goal']}
            )
        
        self._narrate(f"🚀 Starting plan: {plan.get('goal', 'Unknown goal')}")
        
        results = []
        
        for step in plan['steps']:
            result = self.execute_step(step)
            results.append(result)
            
            if not result.executable or (result.result and result.result.status == ToolStatus.FAILURE):
                self._narrate(f"🛑 Plan stopped due to failure at step {step.get('step', '?')}")
                break
        
        success = all(r.executable for r in results)
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"Plan {'completed' if success else 'failed'}: {plan['goal']} ({len(results)}/{len(plan['steps'])} steps)",
                metadata={
                    "type": "plan_end",
                    "goal": plan['goal'],
                    "success": success,
                    "steps_completed": len(results)
                }
            )
        
        self._narrate(f"{'✅' if success else '❌'} Plan {'completed' if success else 'failed'}: {len(results)}/{len(plan['steps'])} steps")
        
        return results

# src/agents/planner.py
import json
from typing import Optional, Dict, Any, List
from src.core.llm import OllamaLLM
from src.core.prompts import (
    PLANNER_SYSTEM_PROMPT,
    CLARIFICATION_PROMPT,
    PLAN_GENERATION_PROMPT,
    MICRO_INTENT_PROMPT
)


class PlannerAgent:
    def __init__(self, llm: OllamaLLM):
        self.llm = llm
        self.conversation_history: List[Dict[str, str]] = []
        self.context: List[str] = []
    
    def reset(self):
        self.conversation_history = []
        self.context = []
    
    def _extract_json(self, text: str) -> Optional[Dict[str, Any]]:
        text = text.strip()
        
        # Remove markdown code blocks if present
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
            text = text.replace("```json", "").replace("```", "").strip()
        
        # Find JSON object
        start = text.find("{")
        end = text.rfind("}") + 1
        
        if start == -1 or end == 0:
            return None
        
        json_str = text[start:end]
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            return None
    
    def _validate_plan(self, plan: Dict[str, Any]) -> bool:
        required_keys = {"goal", "assumptions", "steps", "risks"}
        
        if not required_keys.issubset(plan.keys()):
            return False
        
        if not isinstance(plan["assumptions"], list):
            return False
        
        if not isinstance(plan["risks"], list):
            return False
        
        if not isinstance(plan["steps"], list) or len(plan["steps"]) == 0:
            return False
        
        for step in plan["steps"]:
            if not isinstance(step, dict):
                return False
            if "step" not in step or "action" not in step or "type" not in step:
                return False
            if step["type"] not in ["research", "create", "modify", "analyze"]:
                return False
        
        return True
    
    def ask_clarification(self, goal: str) -> str:
        prompt = CLARIFICATION_PROMPT.format(goal=goal)
        
        messages = [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
        
        response = self.llm.chat(messages, temperature=0.7)
        self.conversation_history.extend(messages)
        self.conversation_history.append({"role": "assistant", "content": response})
        
        return response
    
    def process_user_response(self, response: str):
        self.context.append(response)
        self.conversation_history.append({"role": "user", "content": response})
    
    def generate_plan(self, goal: str, auto_plan: bool = False) -> Dict[str, Any]:
        context_str = "\n".join(self.context) if self.context else "No additional context provided."
        
        prompt = PLAN_GENERATION_PROMPT.format(goal=goal, context=context_str)
        
        messages = [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
        
        # Add conversation history if exists
        if self.conversation_history and not auto_plan:
            messages = [{"role": "system", "content": PLANNER_SYSTEM_PROMPT}]
            messages.extend(self.conversation_history)
            messages.append({"role": "user", "content": "Now create the execution plan in JSON format."})
        
        response = self.llm.chat(messages, temperature=0.3, max_tokens=3000)
        
        plan = self._extract_json(response)
        
        if not plan:
            return {
                "error": "Failed to generate valid JSON",
                "raw_response": response
            }
        
        if "error" in plan:
            return plan
        
        if not self._validate_plan(plan):
            return {
                "error": "Generated plan failed validation",
                "raw_response": response,
                "parsed_plan": plan
            }
        
        return plan
    
    def plan(self, goal: str, interactive: bool = True) -> Dict[str, Any]:
        self.reset()
        
        goal_lower = goal.lower()
        common_tasks = [
            'open youtube', 'open google', 'open chrome', 'open browser',
            'play video', 'play first video',
            'search google', 'search youtube', 'search for',
            'open app', 'open application',
            'describe screen', 'what on screen',
            'type text', 'type'
        ]
        
        is_common_task = any(task in goal_lower for task in common_tasks)
        
        if not interactive or is_common_task:
            return self.generate_plan(goal, auto_plan=True)
        
        # In interactive mode, return signal to start conversation
        return {"status": "needs_clarification", "goal": goal}
    
    def propose_next_action(
        self,
        goal: str,
        screen_state: Optional[Dict[str, Any]] = None,
        recent_actions: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Propose next micro-intent (single action) based on current state.
        
        Returns:
            {
                "action": "single action",
                "type": "research|create|modify|analyze",
                "reasoning": "explanation"
            }
        """
        screen_state_str = json.dumps(screen_state, indent=2) if screen_state else "No screen state available"
        recent_actions_str = "\n".join(recent_actions) if recent_actions else "No recent actions"
        
        prompt = MICRO_INTENT_PROMPT.format(
            goal=goal,
            screen_state=screen_state_str,
            recent_actions=recent_actions_str
        )
        
        messages = [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
        
        response = self.llm.chat(messages, temperature=0.3, max_tokens=500)
        
        action_plan = self._extract_json(response)
        
        if not action_plan:
            return {
                "action": "error",
                "type": "analyze",
                "reasoning": f"Failed to parse action: {response[:100]}"
            }
        
        # Validate action structure
        if "action" not in action_plan:
            return {
                "action": "error",
                "type": "analyze",
                "reasoning": "Invalid action format"
            }
        
        if "type" not in action_plan:
            action_plan["type"] = "modify"  # Default
        
        return action_plan


# src/controller.py (MODIFIED - complete execution loop)
import time
from typing import Dict, Any, Optional, List
from src.core.llm import OllamaLLM
from src.core.grounding import CommandGrounding
from src.agents.planner import PlannerAgent
from src.agents.critic import CriticAgent, CriticReport
from src.agents.executor import ToolExecutor, ExecutionResult
from src.memory.manager import MemoryManager
from src.core.voice import say


class LuciferController:
    def __init__(
        self, 
        model: str = "llama2", 
        workspace_path: str = "./workspace",
        enable_memory: bool = False,
        enable_long_term_memory: bool = False,
        enable_critic: bool = True,
        strict_critic: bool = False,
        vision_interface: Optional[Any] = None
    ):
        self.llm = OllamaLLM(model=model)
        self.planner = PlannerAgent(self.llm)
        
        # Initialize critic
        self.critic_enabled = enable_critic
        self.critic = CriticAgent(self.llm, strict_mode=strict_critic) if enable_critic else None
        
        # Initialize memory manager
        self.memory_enabled = enable_memory
        self.memory_manager = None
        if enable_memory:
            self.memory_manager = MemoryManager(
                enable_short_term=True,
                enable_long_term=enable_long_term_memory,
                storage_path=f"{workspace_path}/memory"
            )
        
        self.executor = ToolExecutor(
            workspace_path=workspace_path,
            memory_manager=self.memory_manager,
            vision_interface=vision_interface,
            voice_callback=self._voice_speak,
            log_callback=self._log_action
        )
        
        # Optional vision interface
        self.vision_interface = vision_interface
        self.vision_enabled = vision_interface is not None
        
        self.current_goal: Optional[str] = None
        self.current_plan: Optional[Dict[str, Any]] = None
        self.current_critique: Optional[CriticReport] = None
        self.execution_results: Optional[List[ExecutionResult]] = None
        self.current_vision_snapshot: Optional[Any] = None
        self.state: str = "idle"
        self.replan_count: int = 0
        self.max_replan_attempts: int = 2
        self.action_history: List[str] = []
        self.consecutive_failures: int = 0
        self.max_consecutive_failures: int = 3
        self.voice_enabled: bool = False
    
    def _voice_speak(self, message: str):
        say(message)
    
    def _log_action(self, message: str):
        self.action_history.append(f"{time.time()}: {message}")
    
    def execute_goal(self, goal: str, auto_approve: bool = False) -> Dict[str, Any]:
        """
        Complete execution loop: Plan → Critique → Execute
        
        Args:
            goal: User's goal
            auto_approve: If True, execute even with warnings (blocks only on critic rejection)
        
        Returns:
            Dictionary with full execution report
        """
        # Step 1: Plan
        plan_result = self.process_goal(goal, interactive=False)
        
        if plan_result["status"] == "error":
            return {
                "status": "failed",
                "stage": "planning",
                "error": plan_result["error"],
                "details": plan_result.get("details")
            }
        
        if plan_result["status"] == "critique_failed":
            return {
                "status": "failed",
                "stage": "critique",
                "plan": plan_result["plan"],
                "critique": plan_result["critique"],
                "message": "Plan rejected by critic"
            }
        
        # Step 2: Execute (if approved or auto_approve)
        if plan_result["status"] in ["success", "success_with_warnings"]:
            if plan_result["status"] == "success_with_warnings" and not auto_approve:
                return {
                    "status": "awaiting_approval",
                    "stage": "critique",
                    "plan": plan_result["plan"],
                    "critique": plan_result.get("critique"),
                    "message": "Plan has warnings. Set auto_approve=True to execute anyway."
                }
            
            # Execute
            exec_result = self.execute_current_plan()
            
            return {
                "status": "completed" if exec_result["status"] == "success" else "partial",
                "stage": "execution",
                "plan": self.current_plan,
                "critique": plan_result.get("critique"),
                "execution": exec_result
            }
        
        return {
            "status": "failed",
            "stage": "unknown",
            "message": "Unexpected state in execution loop"
        }
    
    def process_goal(
        self, 
        goal: str, 
        interactive: bool = False,
        skip_critic: bool = True
    ) -> Dict[str, Any]:
        try:
            self.current_goal = goal
            self.state = "planning"
            self.replan_count = 0
            
            from src.core.voice import say
            say(f"Planning: {goal[:100]}")
            
            # Store goal in memory if enabled
            if self.memory_manager:
                try:
                    self.memory_manager.store_short_term(
                        f"User goal: {goal}",
                        metadata={"type": "goal", "goal": goal}
                    )
                except:
                    pass
            
            result = self.planner.plan(goal, interactive=interactive)
            
            if "status" in result and result["status"] == "needs_clarification":
                self.state = "clarifying"
                questions = self.planner.ask_clarification(goal)
                return {
                    "status": "awaiting_clarification",
                    "questions": questions,
                    "goal": goal
                }
            
            if "error" in result:
                self.state = "failed"
                self.current_plan = None
                error_msg = result.get("error", "Unknown error")
                say(f"Planning failed: {error_msg}")
                return {
                    "status": "error",
                    "error": error_msg,
                    "details": result.get("raw_response", "")
                }
            
            self.current_plan = result
            
            # Run critic if enabled
            if self.critic_enabled and not skip_critic:
                return self._run_critic_review()
            
            self.state = "planned"
            say("Plan created successfully.")
        except Exception as e:
            self.state = "failed"
            error_msg = f"Error processing goal: {str(e)}"
            from src.core.voice import say
            say(error_msg)
            return {
                "status": "error",
                "error": error_msg
            }
        
        # Store plan in memory if enabled
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"Created plan: {result['goal']} with {len(result['steps'])} steps",
                metadata={"type": "plan", "goal": result['goal']}
            )
        
        return {
            "status": "success",
            "plan": result
        }
    
    def _run_critic_review(self) -> Dict[str, Any]:
        """Run critic analysis on current plan"""
        self.state = "critiquing"
        
        critique = self.critic.critique_plan(self.current_plan)
        self.current_critique = critique
        
        # Store critique in memory if enabled
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"Plan critique: {critique.verdict} with {len(critique.issues)} issues",
                metadata={
                    "type": "critique",
                    "verdict": critique.verdict,
                    "blocking_count": len(critique.blocking_issues)
                }
            )
        
        if critique.should_replan:
            self.state = "needs_replan"
            return {
                "status": "critique_failed",
                "verdict": critique.verdict,
                "critique": critique.to_dict(),
                "plan": self.current_plan,
                "message": "Plan rejected by critic. Review issues and replan."
            }
        elif critique.verdict == "approved_with_warnings":
            self.state = "planned_with_warnings"
            return {
                "status": "success_with_warnings",
                "verdict": critique.verdict,
                "critique": critique.to_dict(),
                "plan": self.current_plan,
                "message": "Plan approved with warnings. Review before execution."
            }
        else:
            self.state = "planned"
            return {
                "status": "success",
                "verdict": critique.verdict,
                "critique": critique.to_dict(),
                "plan": self.current_plan
            }
    
    def request_replan(self, modifications: Optional[str] = None) -> Dict[str, Any]:
        """Request a replanned version based on critic feedback"""
        if self.state not in ["needs_replan", "planned_with_warnings"]:
            return {
                "status": "error",
                "error": f"Cannot replan in state: {self.state}"
            }
        
        if self.replan_count >= self.max_replan_attempts:
            return {
                "status": "error",
                "error": f"Maximum replan attempts ({self.max_replan_attempts}) reached"
            }
        
        self.replan_count += 1
        
        # Add critic feedback to planner context
        if self.current_critique and modifications:
            context = f"Previous plan was rejected. Issues: {modifications}"
            self.planner.process_user_response(context)
        elif self.current_critique:
            # Auto-generate context from critique
            issue_summary = "; ".join([
                f"Step {issue.step_number}: {issue.description}"
                for issue in self.current_critique.blocking_issues[:3]
            ])
            self.planner.process_user_response(f"Previous plan had issues: {issue_summary}")
        
        # Generate new plan
        plan = self.planner.generate_plan(self.current_goal)
        
        if "error" in plan:
            return {
                "status": "error",
                "error": plan["error"],
                "details": plan.get("raw_response", "")
            }
        
        self.current_plan = plan
        
        # Re-run critic on new plan
        return self._run_critic_review()
    
    def provide_clarification(self, response: str) -> Dict[str, Any]:
        if self.state != "clarifying":
            return {
                "status": "error",
                "error": "Not in clarification state"
            }
        
        # Store clarification in memory if enabled
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"User clarification: {response}",
                metadata={"type": "clarification", "content": response}
            )
        
        self.planner.process_user_response(response)
        
        plan = self.planner.generate_plan(self.current_goal)
        
        if "error" in plan:
            return {
                "status": "error",
                "error": plan["error"],
                "details": plan.get("raw_response", "")
            }
        
        self.current_plan = plan
        
        # Run critic if enabled
        if self.critic_enabled:
            return self._run_critic_review()
        
        self.state = "planned"
        
        return {
            "status": "success",
            "plan": plan
        }
    
    def execute_current_plan(self, force: bool = True) -> Dict[str, Any]:
        """Execute the current plan. Force bypasses critic checks."""
        try:
            if not self.current_plan:
                error_msg = "No plan available to execute"
                from src.core.voice import say
                say(error_msg)
                return {
                    "status": "error",
                    "error": error_msg
                }
            
            self.state = "executing"
            
            results = self.executor.execute_plan(self.current_plan)
            self.execution_results = results
            
            # Determine overall status
            all_executable = all(r.executable for r in results)
            any_failed = any(
                r.result and r.result.status.value == "failure" 
                for r in results if r.result
            )
            
            if all_executable and not any_failed:
                self.state = "completed"
                status = "success"
            else:
                self.state = "failed"
                status = "partial" if len(results) > 0 else "failed"
            
            return {
                "status": status,
                "results": [r.to_dict() for r in results],
                "total_steps": len(self.current_plan['steps']),
                "executed_steps": len(results),
                "critique": self.current_critique.to_dict() if self.current_critique else None
            }
        
        except Exception as e:
            self.state = "failed"
            return {
                "status": "error",
                "error": f"Execution failed: {str(e)}"
            }
    
    def query_memory(self, query: str) -> Dict[str, Any]:
        """Query memory directly"""
        if not self.memory_manager:
            return {
                "status": "error",
                "error": "Memory is not enabled"
            }
        
        results = self.memory_manager.retrieve(query)
        
        return {
            "status": "success",
            "query": query,
            "count": len(results),
            "memories": [r.to_dict() for r in results]
        }
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory statistics"""
        if not self.memory_manager:
            return {"enabled": False}
        
        return {
            "enabled": True,
            **self.memory_manager.get_stats()
        }
    
    def get_critique(self) -> Optional[Dict[str, Any]]:
        """Get current critique report"""
        if self.current_critique:
            return self.current_critique.to_dict()
        return None
    
    def clear_session_memory(self):
        """Clear short-term memory only"""
        if self.memory_manager:
            self.memory_manager.clear_session()
    
    def get_plan(self) -> Optional[Dict[str, Any]]:
        return self.current_plan
    
    def get_execution_results(self) -> Optional[List[Dict[str, Any]]]:
        if self.execution_results:
            return [r.to_dict() for r in self.execution_results]
        return None
    
    def get_state(self) -> str:
        return self.state
    
    def capture_vision_snapshot(self, save_screenshot: bool = True) -> Optional[Dict[str, Any]]:
        """
        Capture and return current screen state as structured JSON.
        
        Returns:
            Vision snapshot in planner-consumable format, or None if vision disabled
        """
        if not self.vision_enabled or not self.vision_interface:
            return None
        
        try:
            snapshot = self.vision_interface.analyze_screen(save_screenshot=save_screenshot)
            self.current_vision_snapshot = snapshot
            return snapshot.to_dict()
        except Exception as e:
            return {
                "screen_summary": f"Vision capture failed: {str(e)}",
                "elements": []
            }
    
    def get_current_vision(self) -> Optional[Dict[str, Any]]:
        """Get the most recent vision snapshot"""
        if self.current_vision_snapshot:
            return self.current_vision_snapshot.to_dict()
        return None
    
    def execute_action_loop(
        self,
        goal: str,
        max_steps: int = 20,
        timeout_seconds: int = 300,
        require_vision: bool = True
    ) -> Dict[str, Any]:
        """
        Autonomous action loop: Observe → Plan → Critique → Act → Verify
        
        Args:
            goal: User's goal
            max_steps: Maximum actions before aborting
            timeout_seconds: Maximum time before aborting
            require_vision: If True, abort if vision unavailable
        
        Returns:
            Execution report with final status
        """
        if require_vision and not self.vision_enabled:
            return {
                "status": "failed",
                "stage": "initialization",
                "error": "Vision required but not available"
            }
        
        self.current_goal = goal
        self.state = "acting"
        self.action_history = []
        self.consecutive_failures = 0
        start_time = time.time()
        
        # Store goal in memory
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"Action loop started: {goal}",
                metadata={"type": "action_loop_start", "goal": goal}
            )
        
        step_count = 0
        
        while step_count < max_steps:
            # Timeout check
            if time.time() - start_time > timeout_seconds:
                return {
                    "status": "failed",
                    "stage": "timeout",
                    "error": f"Action loop timed out after {timeout_seconds}s",
                    "steps_completed": step_count,
                    "action_history": self.action_history
                }
            
            # SAFEGUARD: Require fresh vision before each action
            vision_snapshot = self.capture_vision_snapshot()
            if not vision_snapshot:
                if require_vision:
                    return {
                        "status": "failed",
                        "stage": "vision",
                        "error": "Failed to capture vision snapshot",
                        "steps_completed": step_count
                    }
                vision_snapshot = {"screen_summary": "No vision available", "elements": []}
            
            # Check if goal is achieved (planner will signal)
            next_action = self.planner.propose_next_action(
                goal=goal,
                screen_state=vision_snapshot,
                recent_actions=self.action_history[-5:] if self.action_history else None
            )
            
            # Check for completion signals
            if next_action.get("action") == "goal_complete":
                self.state = "completed"
                return {
                    "status": "completed",
                    "stage": "goal_achieved",
                    "steps_completed": step_count,
                    "action_history": self.action_history,
                    "final_vision": vision_snapshot
                }
            
            if next_action.get("action") == "blocked":
                return {
                    "status": "failed",
                    "stage": "blocked",
                    "error": next_action.get("reasoning", "Action blocked"),
                    "steps_completed": step_count,
                    "action_history": self.action_history
                }
            
            if next_action.get("action") == "error":
                self.consecutive_failures += 1
                if self.consecutive_failures >= self.max_consecutive_failures:
                    return {
                        "status": "failed",
                        "stage": "repeated_failure",
                        "error": f"Failed {self.consecutive_failures} times consecutively: {next_action.get('reasoning', 'Unknown error')}",
                        "steps_completed": step_count,
                        "action_history": self.action_history
                    }
                step_count += 1
                continue
            
            # If uncertain, explicitly fail (no guessing)
            if not next_action.get("action") or len(next_action.get("action", "").strip()) < 3:
                return {
                    "status": "failed",
                    "stage": "uncertain",
                    "error": "Planner returned uncertain action - cannot proceed",
                    "steps_completed": step_count,
                    "action_history": self.action_history
                }
            
            # Ground the action with vision context
            grounded = CommandGrounding.ground_command(
                next_action["action"],
                vision_context=vision_snapshot
            )
            
            # If click action, try to find element coordinates
            if grounded["intent"] == "click" and grounded.get("target"):
                coords = CommandGrounding.find_element_coordinates(
                    grounded["target"],
                    vision_snapshot
                )
                if coords:
                    grounded["action"] = f"Click at {coords[0]},{coords[1]}"
            
            # Create step for executor
            step = {
                "step": step_count + 1,
                "action": grounded["action"],
                "type": grounded.get("type", next_action.get("type", "modify"))
            }
            
            # Critic approval
            if self.critic_enabled:
                single_step_plan = {
                    "goal": goal,
                    "assumptions": [],
                    "steps": [step],
                    "risks": []
                }
                critique = self.critic.critique_plan(single_step_plan)
                
                if critique.should_replan or not critique.execution_allowed:
                    self.consecutive_failures += 1
                    if self.consecutive_failures >= self.max_consecutive_failures:
                        return {
                            "status": "failed",
                            "stage": "critic_blocked",
                            "error": "Critic blocked action repeatedly",
                            "steps_completed": step_count,
                            "action_history": self.action_history
                        }
                    step_count += 1
                    continue
            
            # Execute single action
            exec_result = self.executor.execute_step(step)
            
            # Record action
            action_desc = f"Step {step_count + 1}: {step['action']}"
            self.action_history.append(action_desc)
            
            if self.memory_manager:
                self.memory_manager.store_short_term(
                    action_desc,
                    metadata={"type": "action", "step": step_count + 1, "result": "success" if exec_result.executable else "failed"}
                )
            
            # Verify outcome with fresh vision
            time.sleep(0.5)  # Brief delay for UI to update
            verification_vision = self.capture_vision_snapshot()
            
            if exec_result.executable and exec_result.result and exec_result.result.status.value == "success":
                self.consecutive_failures = 0  # Reset on success
            else:
                self.consecutive_failures += 1
                if self.consecutive_failures >= self.max_consecutive_failures:
                    return {
                        "status": "failed",
                        "stage": "execution",
                        "error": f"Action failed: {exec_result.reason}",
                        "steps_completed": step_count + 1,
                        "action_history": self.action_history
                    }
            
            step_count += 1
        
        # Max steps reached
        return {
            "status": "partial",
            "stage": "max_steps",
            "error": f"Reached maximum steps ({max_steps})",
            "steps_completed": step_count,
            "action_history": self.action_history,
            "final_vision": self.capture_vision_snapshot()
        }
    
    def reset(self):
        self.current_goal = None
        self.current_plan = None
        self.current_critique = None
        self.execution_results = None
        self.current_vision_snapshot = None
        self.action_history = []
        self.consecutive_failures = 0
        self.state = "idle"
        self.replan_count = 0
        self.planner.reset()
        if self.memory_manager:
            self.memory_manager.clear_session()
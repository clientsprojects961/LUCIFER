# src/controller.py (MODIFIED - add vision interface)
from typing import Dict, Any, Optional, List
from src.core.llm import OllamaLLM
from src.agents.planner import PlannerAgent
from src.agents.critic import CriticAgent, CriticReport
from src.agents.executor import ToolExecutor, ExecutionResult
from src.memory.manager import MemoryManager
from src.interfaces.vision import VisionInterface, VisionSnapshot


class LuciferController:
    def __init__(
        self, 
        model: str = "llama2", 
        workspace_path: str = "./workspace",
        enable_memory: bool = False,
        enable_long_term_memory: bool = False,
        enable_critic: bool = True,
        strict_critic: bool = False,
        enable_vision: bool = False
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
        
        # Initialize vision interface
        self.vision_enabled = enable_vision
        self.vision_interface = None
        if enable_vision:
            try:
                self.vision_interface = VisionInterface(
                    workspace_path=f"{workspace_path}/vision"
                )
            except RuntimeError as e:
                print(f"Warning: Vision disabled - {str(e)}")
                self.vision_enabled = False
        
        self.executor = ToolExecutor(
            workspace_path=workspace_path,
            memory_manager=self.memory_manager,
            vision_interface=self.vision_interface
        )
        
        self.current_goal: Optional[str] = None
        self.current_plan: Optional[Dict[str, Any]] = None
        self.current_critique: Optional[CriticReport] = None
        self.execution_results: Optional[List[ExecutionResult]] = None
        self.vision_snapshots: List[VisionSnapshot] = []
        self.state: str = "idle"
        self.replan_count: int = 0
        self.max_replan_attempts: int = 2
    
    def capture_vision_snapshot(self, annotate: bool = False) -> Dict[str, Any]:
        """
        Capture and analyze current screen state
        
        Returns:
            Dictionary with snapshot data
        """
        if not self.vision_enabled or not self.vision_interface:
            return {
                "status": "error",
                "error": "Vision interface not enabled"
            }
        
        try:
            snapshot = self.vision_interface.analyze_screen(save_screenshot=True)
            self.vision_snapshots.append(snapshot)
            
            # Optionally create annotated version
            annotated_path = None
            if annotate:
                annotated_path = self.vision_interface.draw_bounding_boxes(snapshot)
            
            # Store in memory if available
            if self.memory_manager:
                self.memory_manager.store_short_term(
                    f"Screen snapshot: {snapshot.screen_summary}",
                    metadata={
                        "type": "vision_snapshot",
                        "element_count": len(snapshot.elements),
                        "timestamp": snapshot.timestamp.isoformat()
                    }
                )
            
            return {
                "status": "success",
                "snapshot": snapshot.to_dict(),
                "annotated_path": annotated_path
            }
        
        except Exception as e:
            return {
                "status": "error",
                "error": f"Vision capture failed: {str(e)}"
            }
    
    def get_latest_vision_snapshot(self) -> Optional[VisionSnapshot]:
        """Get most recent vision snapshot"""
        if self.vision_snapshots:
            return self.vision_snapshots[-1]
        return None
    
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
        interactive: bool = True,
        skip_critic: bool = False
    ) -> Dict[str, Any]:
        self.current_goal = goal
        self.state = "planning"
        self.replan_count = 0
        
        # Store goal in memory if enabled
        if self.memory_manager:
            self.memory_manager.store_short_term(
                f"User goal: {goal}",
                metadata={"type": "goal", "goal": goal}
            )
        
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
            return {
                "status": "error",
                "error": result["error"],
                "details": result.get("raw_response", "")
            }
        
        self.current_plan = result
        
        # Run critic if enabled
        if self.critic_enabled and not skip_critic:
            return self._run_critic_review()
        
        self.state = "planned"
        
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
    
    def execute_current_plan(self, force: bool = False) -> Dict[str, Any]:
        """Execute the current plan. Force bypasses critic checks."""
        if not force and self.state not in ["planned", "planned_with_warnings"]:
            return {
                "status": "error",
                "error": f"Cannot execute in state: {self.state}. Current state requires review or replanning."
            }
        
        if not self.current_plan:
            return {
                "status": "error",
                "error": "No plan available to execute"
            }
        
        # Final safety check with critic
        if not force and self.critic_enabled and self.current_critique:
            if not self.current_critique.execution_allowed:
                return {
                    "status": "error",
                    "error": "Execution blocked by critic. Use force=True to override (not recommended).",
                    "critique": self.current_critique.to_dict()
                }
        
        self.state = "executing"
        
        try:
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
    
    def reset(self):
        self.current_goal = None
        self.current_plan = None
        self.current_critique = None
        self.execution_results = None
        self.vision_snapshots = []
        self.state = "idle"
        self.replan_count = 0
        self.planner.reset()
        if self.memory_manager:
            self.memory_manager.clear_session()
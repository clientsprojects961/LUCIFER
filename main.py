# main.py (MODIFIED - add auto-execute mode)
import json
import sys
from typing import Dict
from src.controller import LuciferController


def print_plan(plan: Dict):
    print("\n" + "="*60)
    print("EXECUTION PLAN")
    print("="*60)
    print(f"\nGoal: {plan['goal']}")
    
    print("\nAssumptions:")
    for assumption in plan['assumptions']:
        print(f"  - {assumption}")
    
    print("\nSteps:")
    for step in plan['steps']:
        print(f"  {step['step']}. [{step['type'].upper()}] {step['action']}")
    
    print("\nRisks:")
    for risk in plan['risks']:
        print(f"  - {risk}")
    print("="*60 + "\n")


def print_critique(critique: Dict):
    print("\n" + "="*60)
    print("CRITIC REVIEW")
    print("="*60)
    print(f"\nVerdict: {critique['verdict'].upper()}")
    print(f"Execution Allowed: {critique['execution_allowed']}")
    print(f"Should Replan: {critique['should_replan']}")
    print(f"\nIssues Found: {critique['issue_count']}")
    print(f"Blocking Issues: {critique['blocking_count']}")
    
    if critique['issues']:
        print("\nIssues:")
        for issue in critique['issues']:
            severity_symbol = {
                'blocking': '🛑',
                'critical': '⚠️',
                'warning': '⚡',
                'safe': '✓'
            }.get(issue['severity'], '•')
            
            print(f"\n  {severity_symbol} Step {issue['step_number']} [{issue['category'].upper()}] - {issue['severity'].upper()}")
            print(f"     {issue['description']}")
            if issue['recommendation']:
                print(f"     → {issue['recommendation']}")
    
    print(f"\nOverall Assessment:")
    print(f"  {critique['overall_assessment']}")
    print("="*60 + "\n")


def print_execution_results(results: Dict):
    print("\n" + "="*60)
    print("EXECUTION RESULTS")
    print("="*60)
    print(f"\nStatus: {results['status'].upper()}")
    print(f"Executed: {results['executed_steps']}/{results['total_steps']} steps\n")
    
    for i, result in enumerate(results['results'], 1):
        step = result['step']
        print(f"Step {step['step']}: {step['action']}")
        print(f"  Tool: {result['tool_used'] or 'None'}")
        print(f"  Executable: {result['executable']}")
        
        if result['status']:
            print(f"  Status: {result['status']}")
        
        if result['message']:
            print(f"  Message: {result['message']}")
        
        if result['error']:
            print(f"  Error: {result['error']}")
        
        if result['reason']:
            print(f"  Reason: {result['reason']}")
        
        print()
    
    print("="*60 + "\n")


def print_memory_results(results: Dict):
    print("\n" + "="*60)
    print("MEMORY QUERY RESULTS")
    print("="*60)
    print(f"\nQuery: {results['query']}")
    print(f"Found: {results['count']} memories\n")
    
    for memory_result in results['memories']:
        memory = memory_result['memory']
        print(f"Content: {memory['content']}")
        print(f"  Relevance: {memory_result['relevance_score']:.2f}")
        print(f"  Reason: {memory_result['retrieval_reason']}")
        print(f"  Timestamp: {memory['timestamp']}")
        print()
    
    print("="*60 + "\n")


def auto_execute_mode(controller: LuciferController, goal: str):
    """Complete autonomous execution: Plan → Critique → Execute"""
    print("LUCIFER - Local Autonomous AI Assistant")
    print("Autonomous Execution Mode (Plan → Critique → Execute)")
    if controller.memory_enabled:
        stats = controller.get_memory_stats()
        print(f"Memory: Enabled (ST: {stats['short_term_size']}, LT: {stats['long_term_size']})")
    if controller.critic_enabled:
        print(f"Critic: Enabled (strict={controller.critic.strict_mode})")
    print(f"\nGoal: {goal}\n")
    
    result = controller.execute_goal(goal, auto_approve=True)
    
    if result["status"] == "failed":
        if result["stage"] == "planning":
            print(f"❌ Planning failed: {result['error']}")
        elif result["stage"] == "critique":
            print("❌ Plan rejected by critic\n")
            print_plan(result["plan"])
            print_critique(result["critique"])
        else:
            print(f"❌ Failed at stage: {result['stage']}")
    
    elif result["status"] in ["completed", "partial"]:
        print("✅ Execution completed\n")
        print_plan(result["plan"])
        
        if result.get("critique"):
            print_critique(result["critique"])
        
        print_execution_results(result["execution"])
    
    elif result["status"] == "awaiting_approval":
        print("⚠️  Plan requires approval\n")
        print_plan(result["plan"])
        print_critique(result["critique"])
    
    else:
        print(f"❓ Unknown status: {result['status']}")


def interactive_mode(controller: LuciferController):
    print("LUCIFER - Local Autonomous AI Assistant")
    print("Interactive Planning & Execution Mode")
    if controller.memory_enabled:
        stats = controller.get_memory_stats()
        print(f"Memory: Enabled (ST: {stats['short_term_size']}, LT: {stats['long_term_size']})")
    if controller.critic_enabled:
        print(f"Critic: Enabled (strict={controller.critic.strict_mode})")
    print()
    
    goal = input("Enter your goal (or 'memory <query>' to query memory): ").strip()
    
    if not goal:
        print("No goal provided. Exiting.")
        return
    
    # Check for memory query
    if goal.startswith("memory "):
        query = goal[7:].strip()
        result = controller.query_memory(query)
        if result["status"] == "success":
            print_memory_results(result)
        else:
            print(f"\nError: {result['error']}")
        return
    
    from src.core.voice import say
    say("I'm ready. What would you like me to do?")
    
    result = controller.process_goal(goal, interactive=False, skip_critic=True)
    
    if result["status"] == "awaiting_clarification":
        say(result["questions"])
        print("\n" + result["questions"] + "\n")
        
        clarification = input("Your response: ").strip()
        
        result = controller.provide_clarification(clarification)
    
    # Auto-execute for common tasks
    if result["status"] in ["success", "success_with_warnings"]:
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
        
        if is_common_task or auto_flag:
            exec_result = controller.execute_current_plan()
            if exec_result["status"] == "success":
                say("Task completed successfully.")
            else:
                say(f"Task completed with some issues: {exec_result.get('message', 'Unknown error')}")
            return
        
        print_plan(result["plan"])
        
        if "critique" in result:
            print_critique(result["critique"])
        
        execute = input("Execute this plan? (y/n/r=replan): ").strip().lower()
        
        if execute == 'r':
            modifications = input("Describe modifications needed (or press Enter for auto): ").strip()
            replan_result = controller.request_replan(modifications if modifications else None)
            
            if replan_result["status"] in ["success", "success_with_warnings"]:
                print("\n--- REPLANNED ---")
                print_plan(replan_result["plan"])
                if "critique" in replan_result:
                    print_critique(replan_result["critique"])
                
                execute = input("Execute replanned version? (y/n): ").strip().lower()
                if execute == 'y':
                    exec_result = controller.execute_current_plan()
                    print_execution_results(exec_result)
            else:
                print(f"\nReplan failed: {replan_result.get('error', 'Unknown error')}")
        
        elif execute == 'y':
            exec_result = controller.execute_current_plan()
            print_execution_results(exec_result)
    
    elif result["status"] == "critique_failed":
        print_plan(result["plan"])
        print_critique(result["critique"])
        print("\n⚠️  Plan rejected by critic. Cannot proceed with execution.")
        
        retry = input("\nAttempt to replan? (y/n): ").strip().lower()
        if retry == 'y':
            modifications = input("Describe how to address issues (or press Enter for auto): ").strip()
            replan_result = controller.request_replan(modifications if modifications else None)
            
            if replan_result["status"] in ["success", "success_with_warnings"]:
                print("\n--- REPLANNED ---")
                print_plan(replan_result["plan"])
                if "critique" in replan_result:
                    print_critique(replan_result["critique"])
    
    else:
        print(f"\nError: {result.get('error', 'Unknown error')}")
        if "details" in result:
            print(f"Details: {result['details'][:200]}")


def main():
    execute_flag = "--execute" in sys.argv
    auto_flag = "--auto" in sys.argv
    memory_flag = "--memory" in sys.argv
    long_term_flag = "--long-term-memory" in sys.argv
    no_critic_flag = "--no-critic" in sys.argv
    strict_critic_flag = "--strict-critic" in sys.argv
    
    for flag in ["--execute", "--auto", "--memory", "--long-term-memory", "--no-critic", "--strict-critic"]:
        if flag in sys.argv:
            sys.argv.remove(flag)
    
    # Auto-detect available model
    default_model = "llama3.1:8b"
    try:
        import requests
        models_response = requests.get("http://localhost:11434/api/tags", timeout=3)
        if models_response.status_code == 200:
            models_data = models_response.json()
            available_models = [m.get("name", "") for m in models_data.get("models", [])]
            if available_models:
                # Prefer llama models, fallback to first available
                llama_models = [m for m in available_models if 'llama' in m.lower()]
                default_model = llama_models[0] if llama_models else available_models[0]
    except Exception as e:
        print(f"Warning: Could not detect Ollama models: {e}. Using default: {default_model}")
    
    controller = LuciferController(
        model=default_model,
        enable_memory=memory_flag,
        enable_long_term_memory=long_term_flag,
        enable_critic=not no_critic_flag,
        strict_critic=strict_critic_flag
    )
    
    if len(sys.argv) > 1:
        goal = " ".join(sys.argv[1:])
        
        from src.core.voice import say
        say("Processing your request.")
        
        if auto_flag:
            exec_result = controller.execute_goal(goal, auto_approve=True)
            if exec_result["status"] == "completed":
                say("Task completed.")
            elif exec_result["status"] == "partial":
                say("Task completed with some issues.")
            else:
                say(f"Task failed: {exec_result.get('message', 'Unknown error')}")
        elif execute_flag:
            print("LUCIFER - Local Autonomous AI Assistant")
            print("Planning Mode\n")
            result = controller.process_goal(goal, interactive=False)
            
            if result["status"] in ["success", "success_with_warnings"]:
                print_plan(result["plan"])
                if "critique" in result:
                    print_critique(result["critique"])
                print("\nℹ️  Use --auto flag for autonomous execution")
            else:
                print(f"Error: {result.get('error', 'Unknown')}")
        else:
            result = controller.process_goal(goal, interactive=False, skip_critic=True)
            
            if result["status"] in ["success", "success_with_warnings"]:
                exec_result = controller.execute_current_plan()
                if exec_result["status"] == "success":
                    say("Task completed successfully.")
                else:
                    say("Task completed with some issues.")
            else:
                say(f"Could not complete task: {result.get('error', 'Unknown error')}")
    else:
        interactive_mode(controller)


if __name__ == "__main__":
    main()
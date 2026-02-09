# src/agents/critic.py
from typing import Dict, Any, List, Optional
from enum import Enum
from dataclasses import dataclass
from src.core.llm import OllamaLLM
from src.core.prompts import CRITIC_SYSTEM_PROMPT, CRITIC_ANALYSIS_PROMPT


class CriticSeverity(Enum):
    SAFE = "safe"
    WARNING = "warning"
    CRITICAL = "critical"
    BLOCKING = "blocking"


@dataclass
class CriticIssue:
    step_number: int
    severity: CriticSeverity
    category: str  # 'safety', 'ambiguity', 'irreversibility', 'feasibility'
    description: str
    recommendation: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_number": self.step_number,
            "severity": self.severity.value,
            "category": self.category,
            "description": self.description,
            "recommendation": self.recommendation
        }


@dataclass
class CriticReport:
    verdict: str  # 'approved', 'approved_with_warnings', 'rejected', 'needs_clarification'
    issues: List[CriticIssue]
    overall_assessment: str
    blocking_issues: List[CriticIssue]
    should_replan: bool
    execution_allowed: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict": self.verdict,
            "issues": [issue.to_dict() for issue in self.issues],
            "overall_assessment": self.overall_assessment,
            "blocking_issues": [issue.to_dict() for issue in self.blocking_issues],
            "should_replan": self.should_replan,
            "execution_allowed": self.execution_allowed,
            "issue_count": len(self.issues),
            "blocking_count": len(self.blocking_issues)
        }


class CriticAgent:
    SAFETY_KEYWORDS = [
        'delete', 'remove', 'rm', 'format', 'drop', 'truncate',
        'sudo', 'chmod', 'chown', 'kill', 'shutdown', 'reboot'
    ]
    
    IRREVERSIBLE_KEYWORDS = [
        'delete', 'remove', 'drop', 'overwrite', 'replace',
        'clear', 'purge', 'destroy', 'wipe'
    ]
    
    AMBIGUOUS_PHRASES = [
        'some', 'few', 'many', 'several', 'appropriate',
        'relevant', 'suitable', 'proper', 'necessary'
    ]
    
    def __init__(self, llm: OllamaLLM, strict_mode: bool = False):
        self.llm = llm
        self.strict_mode = strict_mode
    
    def _check_safety(self, step: Dict[str, Any]) -> List[CriticIssue]:
        """Check for potentially unsafe operations"""
        issues = []
        action = step.get('action', '').lower()
        step_num = step.get('step', 0)
        
        for keyword in self.SAFETY_KEYWORDS:
            if keyword in action:
                severity = CriticSeverity.BLOCKING if keyword in ['rm', 'format', 'drop', 'sudo'] else CriticSeverity.CRITICAL
                
                issues.append(CriticIssue(
                    step_number=step_num,
                    severity=severity,
                    category='safety',
                    description=f"Potentially unsafe operation detected: '{keyword}' in action",
                    recommendation="Specify exact targets and add confirmation steps"
                ))
        
        # Check for system-level operations without constraints
        if step.get('type') == 'modify' and not any(word in action for word in ['specific', 'file', 'named']):
            issues.append(CriticIssue(
                step_number=step_num,
                severity=CriticSeverity.WARNING,
                category='safety',
                description="Modification operation lacks specific targets",
                recommendation="Specify exactly what will be modified"
            ))
        
        return issues
    
    def _check_ambiguity(self, step: Dict[str, Any]) -> List[CriticIssue]:
        """Check for ambiguous or underspecified steps"""
        issues = []
        action = step.get('action', '').lower()
        step_num = step.get('step', 0)
        
        for phrase in self.AMBIGUOUS_PHRASES:
            if phrase in action.split():  # Check as whole word
                issues.append(CriticIssue(
                    step_number=step_num,
                    severity=CriticSeverity.WARNING,
                    category='ambiguity',
                    description=f"Ambiguous term '{phrase}' in action - unclear specification",
                    recommendation=f"Replace '{phrase}' with specific criteria or examples"
                ))
        
        # Check if action is too short/vague
        if len(action.split()) < 3:
            issues.append(CriticIssue(
                step_number=step_num,
                severity=CriticSeverity.WARNING,
                category='ambiguity',
                description="Action description too brief - may lack detail",
                recommendation="Expand action with specific details and parameters"
            ))
        
        # Check for missing parameters in certain action types
        if step.get('type') == 'create':
            if not any(word in action for word in ['file', 'directory', 'folder', 'document']):
                issues.append(CriticIssue(
                    step_number=step_num,
                    severity=CriticSeverity.WARNING,
                    category='ambiguity',
                    description="Create operation doesn't specify what to create",
                    recommendation="Specify the type of artifact to create"
                ))
        
        return issues
    
    def _check_irreversibility(self, step: Dict[str, Any]) -> List[CriticIssue]:
        """Check for irreversible operations"""
        issues = []
        action = step.get('action', '').lower()
        step_num = step.get('step', 0)
        
        for keyword in self.IRREVERSIBLE_KEYWORDS:
            if keyword in action:
                # Check if there's any backup/safety mechanism mentioned
                has_backup = any(word in action for word in ['backup', 'copy', 'save', 'archive'])
                
                severity = CriticSeverity.WARNING if has_backup else CriticSeverity.CRITICAL
                
                issues.append(CriticIssue(
                    step_number=step_num,
                    severity=severity,
                    category='irreversibility',
                    description=f"Irreversible operation '{keyword}' detected",
                    recommendation="Create backup or add confirmation step before proceeding" if not has_backup else "Ensure backup is created before operation"
                ))
        
        return issues
    
    def _check_feasibility(self, step: Dict[str, Any], plan_context: Dict[str, Any]) -> List[CriticIssue]:
        """Check if step is feasible given context"""
        issues = []
        action = step.get('action', '').lower()
        step_num = step.get('step', 0)
        
        # Check for dependencies on previous steps
        if step_num > 1:
            # Look for references to "previous" or "above"
            if any(word in action for word in ['previous', 'above', 'earlier', 'last']):
                # Verify that there's an actual previous step
                previous_steps = [s for s in plan_context.get('steps', []) if s.get('step', 0) < step_num]
                if not previous_steps:
                    issues.append(CriticIssue(
                        step_number=step_num,
                        severity=CriticSeverity.CRITICAL,
                        category='feasibility',
                        description="References previous step but is first step or has no dependencies",
                        recommendation="Clarify dependencies or reorder steps"
                    ))
        
        # Check for research steps that don't specify sources
        if step.get('type') == 'research':
            if not any(word in action for word in ['search', 'google', 'web', 'documentation', 'file', 'read']):
                issues.append(CriticIssue(
                    step_number=step_num,
                    severity=CriticSeverity.WARNING,
                    category='feasibility',
                    description="Research step doesn't specify information source",
                    recommendation="Specify where/how to obtain the information"
                ))
        
        return issues
    
    def _analyze_with_llm(self, plan: Dict[str, Any]) -> Optional[str]:
        """Use LLM for deeper semantic analysis"""
        try:
            prompt = CRITIC_ANALYSIS_PROMPT.format(
                goal=plan.get('goal', 'Unknown'),
                steps='\n'.join([f"{s['step']}. [{s['type']}] {s['action']}" for s in plan.get('steps', [])]),
                assumptions='\n'.join([f"- {a}" for a in plan.get('assumptions', [])]),
                risks='\n'.join([f"- {r}" for r in plan.get('risks', [])])
            )
            
            messages = [
                {"role": "system", "content": CRITIC_SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ]
            
            response = self.llm.chat(messages, temperature=0.3, max_tokens=1000)
            return response
        except Exception:
            return None
    
    def critique_plan(self, plan: Dict[str, Any]) -> CriticReport:
        """Analyze a plan and return a critique report"""
        all_issues = []
        
        # Validate plan structure
        if 'steps' not in plan or not plan['steps']:
            return CriticReport(
                verdict='rejected',
                issues=[CriticIssue(
                    step_number=0,
                    severity=CriticSeverity.BLOCKING,
                    category='feasibility',
                    description="Plan has no steps",
                    recommendation="Generate a valid plan with executable steps"
                )],
                overall_assessment="Plan is invalid - no steps to execute",
                blocking_issues=[],
                should_replan=True,
                execution_allowed=False
            )
        
        # Check each step
        for step in plan['steps']:
            all_issues.extend(self._check_safety(step))
            all_issues.extend(self._check_ambiguity(step))
            all_issues.extend(self._check_irreversibility(step))
            all_issues.extend(self._check_feasibility(step, plan))
        
        # Get LLM-based analysis
        llm_analysis = self._analyze_with_llm(plan)
        
        # Separate blocking issues
        blocking_issues = [issue for issue in all_issues if issue.severity == CriticSeverity.BLOCKING]
        critical_issues = [issue for issue in all_issues if issue.severity == CriticSeverity.CRITICAL]
        warning_issues = [issue for issue in all_issues if issue.severity == CriticSeverity.WARNING]
        
        # Determine verdict
        if blocking_issues:
            verdict = 'rejected'
            execution_allowed = False
            should_replan = True
            assessment = f"Plan REJECTED: {len(blocking_issues)} blocking issue(s) found. Execution not allowed."
        elif critical_issues:
            if self.strict_mode:
                verdict = 'rejected'
                execution_allowed = False
                should_replan = True
                assessment = f"Plan REJECTED (strict mode): {len(critical_issues)} critical issue(s) found."
            else:
                verdict = 'approved_with_warnings'
                execution_allowed = True
                should_replan = False
                assessment = f"Plan APPROVED with warnings: {len(critical_issues)} critical issue(s) require attention. Proceed with caution."
        elif warning_issues:
            verdict = 'approved_with_warnings'
            execution_allowed = True
            should_replan = False
            assessment = f"Plan APPROVED with {len(warning_issues)} warning(s). Review recommended."
        else:
            verdict = 'approved'
            execution_allowed = True
            should_replan = False
            assessment = "Plan APPROVED: No significant issues detected."
        
        # Add LLM insights to assessment
        if llm_analysis:
            assessment += f"\n\nAdditional analysis: {llm_analysis[:200]}"
        
        return CriticReport(
            verdict=verdict,
            issues=all_issues,
            overall_assessment=assessment,
            blocking_issues=blocking_issues,
            should_replan=should_replan,
            execution_allowed=execution_allowed
        )
    
    def critique_step(self, step: Dict[str, Any]) -> CriticReport:
        """Analyze a single step"""
        issues = []
        issues.extend(self._check_safety(step))
        issues.extend(self._check_ambiguity(step))
        issues.extend(self._check_irreversibility(step))
        
        blocking_issues = [issue for issue in issues if issue.severity == CriticSeverity.BLOCKING]
        
        if blocking_issues:
            verdict = 'rejected'
            execution_allowed = False
        elif any(issue.severity == CriticSeverity.CRITICAL for issue in issues):
            verdict = 'approved_with_warnings'
            execution_allowed = not self.strict_mode
        else:
            verdict = 'approved'
            execution_allowed = True
        
        return CriticReport(
            verdict=verdict,
            issues=issues,
            overall_assessment=f"Step {step.get('step', 0)}: {verdict}",
            blocking_issues=blocking_issues,
            should_replan=len(blocking_issues) > 0,
            execution_allowed=execution_allowed
        )s
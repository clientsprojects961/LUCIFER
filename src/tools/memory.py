# src/tools/memory.py
from typing import Dict, Any
from .base import Tool, ToolResult, ToolStatus
from src.memory.manager import MemoryManager


class MemoryTool(Tool):
    def __init__(self, memory_manager: MemoryManager):
        super().__init__("memory")
        self.memory_manager = memory_manager
        self.capabilities = ["remember", "recall", "retrieve"]
        self.forbidden_actions = []
        self.trigger_patterns = [
            r'\bremember\b',
            r'\brecall\b',
            r'\bmemory\b',
            r'\bretrieve\b',
            r'\bstore\s+memory\b',
            r'\bcheck\s+memory\b',
        ]
    
    def can_handle(self, step: Dict[str, Any]) -> bool:
        action = step.get('action', '').lower()
        keywords = [
            'remember', 'recall', 'memory', 'retrieve',
            'store', 'save memory', 'check memory',
            'what did', 'previous', 'earlier'
        ]
        return any(keyword in action for keyword in keywords)
    
    def _retrieve_memories(self, query: str, threshold: float = 0.4) -> ToolResult:
        try:
            results = self.memory_manager.retrieve(
                query=query,
                short_term_threshold=threshold,
                long_term_threshold=threshold + 0.1,
                limit=5
            )
            
            if not results:
                return self._success(
                    f"No relevant memories found for query: '{query}'",
                    data={"query": query, "memories": []}
                )
            
            memories_data = []
            explanations = []
            
            for result in results:
                memories_data.append({
                    "content": result.entry.content,
                    "metadata": result.entry.metadata,
                    "relevance": result.relevance_score,
                    "reason": result.retrieval_reason,
                    "timestamp": result.entry.timestamp.isoformat()
                })
                explanations.append(
                    f"  - {result.entry.content[:100]}... "
                    f"(score: {result.relevance_score:.2f}, {result.retrieval_reason})"
                )
            
            message = f"Retrieved {len(results)} relevant memories:\n" + "\n".join(explanations)
            
            return self._success(
                message,
                data={
                    "query": query,
                    "count": len(results),
                    "memories": memories_data
                }
            )
        
        except Exception as e:
            return self._failure(
                f"Failed to retrieve memories: {str(e)}",
                "RETRIEVAL_ERROR"
            )
    
    def _store_memory(self, content: str, permanent: bool = False) -> ToolResult:
        try:
            if permanent:
                memory_id = self.memory_manager.store_long_term(
                    content,
                    metadata={"type": "user_requested"}
                )
                memory_type = "long-term"
            else:
                memory_id = self.memory_manager.store_short_term(
                    content,
                    metadata={"type": "user_requested"}
                )
                memory_type = "short-term"
            
            if not memory_id:
                return self._failure(
                    f"{memory_type.capitalize()} memory is disabled",
                    "MEMORY_DISABLED"
                )
            
            return self._success(
                f"Stored in {memory_type} memory: {content[:100]}...",
                data={
                    "memory_id": memory_id,
                    "type": memory_type,
                    "content": content
                }
            )
        
        except Exception as e:
            return self._failure(
                f"Failed to store memory: {str(e)}",
                "STORAGE_ERROR"
            )
    
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        if not self.can_handle(step):
            return self._not_applicable()
        
        action = step.get('action', '').lower()
        
        # Determine operation type
        if any(word in action for word in ['recall', 'retrieve', 'check', 'what did', 'previous']):
            # Extract query
            for keyword in ['recall', 'retrieve', 'check', 'remember']:
                if keyword in action:
                    parts = action.split(keyword, 1)
                    if len(parts) > 1:
                        query = parts[1].strip().strip('"\' ')
                        # Clean up common prefixes
                        for prep in ['about', 'regarding', 'for']:
                            if query.startswith(prep + ' '):
                                query = query[len(prep) + 1:]
                        
                        if query:
                            return self._retrieve_memories(query)
            
            # Fallback: use entire action as query
            return self._retrieve_memories(action)
        
        elif any(word in action for word in ['remember', 'store', 'save']):
            # Extract content to remember
            for keyword in ['remember', 'store', 'save']:
                if keyword in action:
                    parts = action.split(keyword, 1)
                    if len(parts) > 1:
                        content = parts[1].strip().strip('"\' ')
                        if content:
                            # Check if permanent
                            permanent = 'permanent' in action or 'long-term' in action
                            return self._store_memory(content, permanent)
            
            return self._failure(
                "Could not determine what to remember from action",
                "PARSE_ERROR"
            )
        
        else:
            return self._failure(
                f"Unsupported memory operation: {action}",
                "UNSUPPORTED_OPERATION"
            )
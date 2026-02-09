# src/memory/manager.py
from typing import List, Dict, Any, Optional
from .base import RetrievalResult
from .short_term import ShortTermMemory
from .long_term import LongTermMemory


class MemoryManager:
    def __init__(
        self, 
        enable_short_term: bool = True,
        enable_long_term: bool = True,
        short_term_size: int = 10,
        storage_path: str = "./workspace/memory"
    ):
        self.enable_short_term = enable_short_term
        self.enable_long_term = enable_long_term
        
        self.short_term = ShortTermMemory(max_size=short_term_size) if enable_short_term else None
        self.long_term = LongTermMemory(storage_path=storage_path) if enable_long_term else None
    
    def store_short_term(self, content: str, metadata: Dict[str, Any] = None) -> Optional[str]:
        """Store in short-term memory"""
        if not self.enable_short_term or not self.short_term:
            return None
        
        metadata = metadata or {}
        return self.short_term.store(content, metadata)
    
    def store_long_term(self, content: str, metadata: Dict[str, Any] = None) -> Optional[str]:
        """Store in long-term memory"""
        if not self.enable_long_term or not self.long_term:
            return None
        
        metadata = metadata or {}
        return self.long_term.store(content, metadata)
    
    def store_both(self, content: str, metadata: Dict[str, Any] = None) -> Dict[str, Optional[str]]:
        """Store in both short-term and long-term memory"""
        return {
            "short_term_id": self.store_short_term(content, metadata),
            "long_term_id": self.store_long_term(content, metadata)
        }
    
    def retrieve(
        self,
        query: str,
        short_term_threshold: float = 0.3,
        long_term_threshold: float = 0.5,
        limit: int = 5,
        prefer_recent: bool = True
    ) -> List[RetrievalResult]:
        """
        Retrieve relevant memories from both stores.
        
        Args:
            query: Search query
            short_term_threshold: Minimum relevance for short-term memories
            long_term_threshold: Minimum relevance for long-term memories
            limit: Maximum total results
            prefer_recent: If True, prioritize short-term memories
        """
        results = []
        
        # Retrieve from short-term
        if self.enable_short_term and self.short_term:
            st_results = self.short_term.retrieve(
                query, 
                threshold=short_term_threshold,
                limit=limit
            )
            results.extend(st_results)
        
        # Retrieve from long-term
        if self.enable_long_term and self.long_term:
            lt_results = self.long_term.retrieve(
                query,
                threshold=long_term_threshold,
                limit=limit
            )
            results.extend(lt_results)
        
        # Sort by relevance (with recency boost if preferred)
        if prefer_recent:
            # Boost short-term memory scores slightly
            for result in results:
                if result.entry.memory_type.value == "short_term":
                    result.relevance_score *= 1.1
        
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        
        return results[:limit]
    
    def promote_to_long_term(self, short_term_id: str) -> Optional[str]:
        """Move a short-term memory to long-term storage"""
        if not self.short_term or not self.long_term:
            return None
        
        entry = self.short_term.get(short_term_id)
        if not entry:
            return None
        
        return self.long_term.store(entry.content, entry.metadata)
    
    def clear_session(self):
        """Clear only short-term memory (session reset)"""
        if self.short_term:
            self.short_term.clear()
    
    def clear_all(self):
        """Clear all memories"""
        if self.short_term:
            self.short_term.clear()
        if self.long_term:
            self.long_term.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics"""
        return {
            "short_term_enabled": self.enable_short_term,
            "long_term_enabled": self.enable_long_term,
            "short_term_size": self.short_term.size() if self.short_term else 0,
            "long_term_size": self.long_term.size() if self.long_term else 0
        }
# src/memory/short_term.py
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from collections import OrderedDict
from .base import Memory, MemoryEntry, MemoryType, RetrievalResult


class ShortTermMemory(Memory):
    def __init__(self, max_size: int = 10):
        self.max_size = max_size
        self.memories: OrderedDict[str, MemoryEntry] = OrderedDict()
    
    def store(self, content: str, metadata: Dict[str, Any]) -> str:
        memory_id = str(uuid.uuid4())
        
        entry = MemoryEntry(
            id=memory_id,
            content=content,
            metadata=metadata,
            timestamp=datetime.now(),
            memory_type=MemoryType.SHORT_TERM
        )
        
        self.memories[memory_id] = entry
        
        # Evict oldest if exceeding max size
        if len(self.memories) > self.max_size:
            self.memories.popitem(last=False)
        
        return memory_id
    
    def _calculate_recency_score(self, entry: MemoryEntry) -> float:
        """Recent memories get higher scores"""
        age_seconds = (datetime.now() - entry.timestamp).total_seconds()
        # Exponential decay: score drops by half every hour
        half_life = 3600  # 1 hour
        return 2 ** (-age_seconds / half_life)
    
    def _calculate_keyword_score(self, query: str, entry: MemoryEntry) -> float:
        """Simple keyword matching"""
        query_words = set(query.lower().split())
        content_words = set(entry.content.lower().split())
        
        if not query_words:
            return 0.0
        
        overlap = query_words & content_words
        return len(overlap) / len(query_words)
    
    def retrieve(
        self, 
        query: str, 
        threshold: float = 0.3,
        limit: int = 5
    ) -> List[RetrievalResult]:
        results = []
        
        for entry in self.memories.values():
            # Combine recency and keyword matching
            recency_score = self._calculate_recency_score(entry)
            keyword_score = self._calculate_keyword_score(query, entry)
            
            # Weighted combination (70% keyword, 30% recency)
            combined_score = 0.7 * keyword_score + 0.3 * recency_score
            
            if combined_score >= threshold:
                reason_parts = []
                if keyword_score > 0:
                    reason_parts.append(f"keyword match ({keyword_score:.2f})")
                if recency_score > 0.5:
                    reason_parts.append(f"recent memory ({recency_score:.2f})")
                
                reason = f"Short-term: {', '.join(reason_parts)}"
                
                results.append(RetrievalResult(
                    entry=entry,
                    relevance_score=combined_score,
                    retrieval_reason=reason
                ))
                
                # Update access tracking
                entry.access_count += 1
                entry.last_accessed = datetime.now()
        
        # Sort by relevance and limit
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        return results[:limit]
    
    def get(self, memory_id: str) -> Optional[MemoryEntry]:
        entry = self.memories.get(memory_id)
        if entry:
            entry.access_count += 1
            entry.last_accessed = datetime.now()
        return entry
    
    def clear(self):
        self.memories.clear()
    
    def size(self) -> int:
        return len(self.memories)
    
    def get_all(self) -> List[MemoryEntry]:
        """Get all memories in chronological order"""
        return list(self.memories.values())
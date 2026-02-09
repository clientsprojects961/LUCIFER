# src/memory/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional, List, Dict
from datetime import datetime
from enum import Enum


class MemoryType(Enum):
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"


@dataclass
class MemoryEntry:
    id: str
    content: str
    metadata: Dict[str, Any]
    timestamp: datetime
    memory_type: MemoryType
    embedding: Optional[List[float]] = None
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "memory_type": self.memory_type.value,
            "access_count": self.access_count,
            "last_accessed": self.last_accessed.isoformat() if self.last_accessed else None
        }


@dataclass
class RetrievalResult:
    entry: MemoryEntry
    relevance_score: float
    retrieval_reason: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "memory": self.entry.to_dict(),
            "relevance_score": self.relevance_score,
            "retrieval_reason": self.retrieval_reason
        }


class Memory(ABC):
    @abstractmethod
    def store(self, content: str, metadata: Dict[str, Any]) -> str:
        """Store a memory and return its ID"""
        pass
    
    @abstractmethod
    def retrieve(
        self, 
        query: str, 
        threshold: float = 0.5,
        limit: int = 5
    ) -> List[RetrievalResult]:
        """Retrieve relevant memories above threshold"""
        pass
    
    @abstractmethod
    def get(self, memory_id: str) -> Optional[MemoryEntry]:
        """Get a specific memory by ID"""
        pass
    
    @abstractmethod
    def clear(self):
        """Clear all memories"""
        pass
    
    @abstractmethod
    def size(self) -> int:
        """Return number of stored memories"""
        pass


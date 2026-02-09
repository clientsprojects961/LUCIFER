# src/memory/long_term.py
import uuid
import json
import pickle
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from .base import Memory, MemoryEntry, MemoryType, RetrievalResult


class LongTermMemory(Memory):
    def __init__(self, storage_path: str = "./workspace/memory"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.index_file = self.storage_path / "index.json"
        self.embeddings_file = self.storage_path / "embeddings.pkl"
        
        self.index: Dict[str, Dict[str, Any]] = {}
        self.embeddings: Dict[str, List[float]] = {}
        
        self._load()
    
    def _load(self):
        """Load index and embeddings from disk"""
        if self.index_file.exists():
            with open(self.index_file, 'r') as f:
                self.index = json.load(f)
        
        if self.embeddings_file.exists():
            with open(self.embeddings_file, 'rb') as f:
                self.embeddings = pickle.load(f)
    
    def _save(self):
        """Save index and embeddings to disk"""
        with open(self.index_file, 'w') as f:
            json.dump(self.index, f, indent=2)
        
        with open(self.embeddings_file, 'wb') as f:
            pickle.dump(self.embeddings, f)
    
    def _create_simple_embedding(self, text: str) -> List[float]:
        """Create a simple embedding using word hashing (placeholder for real embeddings)"""
        # This is a placeholder - in production, use sentence-transformers or similar
        words = text.lower().split()
        embedding = [0.0] * 128
        
        for word in words:
            hash_val = hash(word)
            for i in range(128):
                embedding[i] += ((hash_val >> i) & 1) / len(words)
        
        # Normalize
        magnitude = sum(x ** 2 for x in embedding) ** 0.5
        if magnitude > 0:
            embedding = [x / magnitude for x in embedding]
        
        return embedding
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        if len(vec1) != len(vec2):
            return 0.0
        
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        return max(0.0, min(1.0, dot_product))
    
    def store(self, content: str, metadata: Dict[str, Any]) -> str:
        memory_id = str(uuid.uuid4())
        
        # Create embedding
        embedding = self._create_simple_embedding(content)
        
        # Store in index
        self.index[memory_id] = {
            "content": content,
            "metadata": metadata,
            "timestamp": datetime.now().isoformat(),
            "access_count": 0,
            "last_accessed": None
        }
        
        # Store embedding
        self.embeddings[memory_id] = embedding
        
        # Persist
        self._save()
        
        return memory_id
    
    def retrieve(
        self, 
        query: str, 
        threshold: float = 0.5,
        limit: int = 5
    ) -> List[RetrievalResult]:
        if not self.index:
            return []
        
        query_embedding = self._create_simple_embedding(query)
        results = []
        
        for memory_id, data in self.index.items():
            if memory_id not in self.embeddings:
                continue
            
            memory_embedding = self.embeddings[memory_id]
            similarity = self._cosine_similarity(query_embedding, memory_embedding)
            
            # Also check metadata relevance
            metadata_boost = 0.0
            if "tags" in data["metadata"]:
                query_words = set(query.lower().split())
                tags = set(tag.lower() for tag in data["metadata"]["tags"])
                if query_words & tags:
                    metadata_boost = 0.1
            
            combined_score = similarity + metadata_boost
            
            if combined_score >= threshold:
                # Build retrieval reason
                reasons = []
                if similarity >= 0.7:
                    reasons.append(f"high semantic similarity ({similarity:.2f})")
                elif similarity >= 0.5:
                    reasons.append(f"moderate semantic similarity ({similarity:.2f})")
                else:
                    reasons.append(f"low semantic similarity ({similarity:.2f})")
                
                if metadata_boost > 0:
                    reasons.append("tag match")
                
                if data["access_count"] > 3:
                    reasons.append(f"frequently accessed ({data['access_count']} times)")
                
                reason = f"Long-term: {', '.join(reasons)}"
                
                # Create entry
                entry = MemoryEntry(
                    id=memory_id,
                    content=data["content"],
                    metadata=data["metadata"],
                    timestamp=datetime.fromisoformat(data["timestamp"]),
                    memory_type=MemoryType.LONG_TERM,
                    embedding=memory_embedding,
                    access_count=data["access_count"],
                    last_accessed=datetime.fromisoformat(data["last_accessed"]) if data["last_accessed"] else None
                )
                
                results.append(RetrievalResult(
                    entry=entry,
                    relevance_score=combined_score,
                    retrieval_reason=reason
                ))
                
                # Update access tracking
                data["access_count"] += 1
                data["last_accessed"] = datetime.now().isoformat()
        
        # Save updated access counts
        if results:
            self._save()
        
        # Sort by relevance and limit
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        return results[:limit]
    
    def get(self, memory_id: str) -> Optional[MemoryEntry]:
        if memory_id not in self.index:
            return None
        
        data = self.index[memory_id]
        
        entry = MemoryEntry(
            id=memory_id,
            content=data["content"],
            metadata=data["metadata"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            memory_type=MemoryType.LONG_TERM,
            embedding=self.embeddings.get(memory_id),
            access_count=data["access_count"],
            last_accessed=datetime.fromisoformat(data["last_accessed"]) if data["last_accessed"] else None
        )
        
        # Update access
        data["access_count"] += 1
        data["last_accessed"] = datetime.now().isoformat()
        self._save()
        
        return entry
    
    def clear(self):
        self.index.clear()
        self.embeddings.clear()
        self._save()
    
    def size(self) -> int:
        return len(self.index)
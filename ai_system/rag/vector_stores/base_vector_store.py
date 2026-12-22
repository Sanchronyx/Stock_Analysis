"""Base Vector Store Interface"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional


class BaseVectorStore(ABC):
    """Abstract base class for vector stores"""

    @abstractmethod
    def add_documents(self, documents: List[Dict[str, Any]]) -> int:
        """Add documents to the store"""
        pass

    @abstractmethod
    def search(
        self,
        query: str,
        k: int = 5,
        search_type: str = "similarity",
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar documents"""
        pass

    @abstractmethod
    def delete(self, ids: List[str]) -> bool:
        """Delete documents by IDs"""
        pass

    @abstractmethod
    def clear(self) -> bool:
        """Clear all documents"""
        pass

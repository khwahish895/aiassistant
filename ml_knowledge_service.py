"""
ML Knowledge Service for AI Assistant
Handles conversation embedding, storage, and semantic retrieval using ChromaDB
"""

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import numpy as np
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MLKnowledgeService:
    """
    Service for managing conversation knowledge using vector embeddings
    """
    
    def __init__(self, persist_directory="./chroma_db"):
        """
        Initialize the ML Knowledge Service
        
        Args:
            persist_directory: Directory to store ChromaDB data
        """
        self.persist_directory = persist_directory
        
        # Initialize ChromaDB client
        self.client = chromadb.Client(Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory=persist_directory
        ))
        
        # Load embedding model (lightweight and fast)
        logger.info("Loading embedding model...")
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        logger.info("Embedding model loaded successfully")
        
        # Get or create collection for conversations
        self.collection = self.client.get_or_create_collection(
            name="conversations",
            metadata={"description": "User conversations for knowledge retrieval"}
        )
        
        logger.info(f"ChromaDB initialized with {self.collection.count()} conversations")
    
    def embed_text(self, text: str) -> List[float]:
        """
        Convert text to vector embedding
        
        Args:
            text: Text to embed
            
        Returns:
            List of floats representing the embedding
        """
        embedding = self.embedding_model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    def store_conversation(
        self, 
        user_id: str,
        user_message: str, 
        bot_response: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        Store a conversation in the vector database
        
        Args:
            user_id: User identifier
            user_message: User's question/message
            bot_response: Bot's response
            metadata: Additional metadata (topic, language, etc.)
            
        Returns:
            ID of the stored conversation
        """
        # Combine user message and bot response for context
        combined_text = f"Question: {user_message}\nAnswer: {bot_response}"
        
        # Generate embedding
        embedding = self.embed_text(combined_text)
        
        # Create unique ID
        conversation_id = f"{user_id}_{datetime.now().timestamp()}"
        
        # Prepare metadata
        meta = {
            "user_id": user_id,
            "user_message": user_message,
            "bot_response": bot_response,
            "timestamp": datetime.now().isoformat(),
            **(metadata or {})
        }
        
        # Store in ChromaDB
        self.collection.add(
            embeddings=[embedding],
            documents=[combined_text],
            metadatas=[meta],
            ids=[conversation_id]
        )
        
        logger.info(f"Stored conversation {conversation_id} for user {user_id}")
        return conversation_id
    
    def search_similar_conversations(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        min_similarity: float = 0.7
    ) -> List[Dict]:
        """
        Search for similar past conversations
        
        Args:
            query: User's current query
            user_id: User identifier (for privacy filtering)
            top_k: Number of results to return
            min_similarity: Minimum similarity threshold (0-1)
            
        Returns:
            List of similar conversations with metadata
        """
        # Generate query embedding
        query_embedding = self.embed_text(query)
        
        # Search in ChromaDB (filtered by user_id)
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where={"user_id": user_id}
        )
        
        # Format results
        similar_conversations = []
        
        if results['metadatas'] and len(results['metadatas'][0]) > 0:
            for i, metadata in enumerate(results['metadatas'][0]):
                # Calculate similarity score (ChromaDB returns distances, convert to similarity)
                distance = results['distances'][0][i]
                similarity = 1 / (1 + distance)  # Convert distance to similarity
                
                if similarity >= min_similarity:
                    similar_conversations.append({
                        'user_message': metadata.get('user_message', ''),
                        'bot_response': metadata.get('bot_response', ''),
                        'similarity': similarity,
                        'timestamp': metadata.get('timestamp', ''),
                        'metadata': metadata
                    })
        
        logger.info(f"Found {len(similar_conversations)} similar conversations for query: {query[:50]}...")
        return similar_conversations
    
    def enhance_prompt_with_context(
        self,
        user_query: str,
        similar_conversations: List[Dict],
        max_context_length: int = 3
    ) -> str:
        """
        Enhance user prompt with relevant context from past conversations
        
        Args:
            user_query: Current user query
            similar_conversations: List of similar past conversations
            max_context_length: Maximum number of contexts to include
            
        Returns:
            Enhanced prompt with context
        """
        if not similar_conversations:
            return user_query
        
        # Take top N most relevant
        top_contexts = similar_conversations[:max_context_length]
        
        # Build context string
        context_parts = []
        for i, conv in enumerate(top_contexts, 1):
            context_parts.append(
                f"Context {i} (relevance: {conv['similarity']:.2f}):\n"
                f"Q: {conv['user_message']}\n"
                f"A: {conv['bot_response']}\n"
            )
        
        context_str = "\n".join(context_parts)
        
        # Construct enhanced prompt
        enhanced_prompt = f"""Based on the following relevant past conversations, please answer the current question.

Previous Context:
{context_str}

Current Question: {user_query}

Please provide a helpful answer that takes into account the context above while directly addressing the current question."""
        
        return enhanced_prompt
    
    def batch_embed_conversations(
        self,
        conversations: List[Tuple[str, str, str]],
        batch_size: int = 100
    ) -> int:
        """
        Batch process and embed existing conversations
        
        Args:
            conversations: List of (user_id, user_message, bot_response) tuples
            batch_size: Number of conversations to process at once
            
        Returns:
            Number of conversations successfully embedded
        """
        total_embedded = 0
        
        for i in range(0, len(conversations), batch_size):
            batch = conversations[i:i + batch_size]
            
            for user_id, user_msg, bot_resp in batch:
                try:
                    self.store_conversation(user_id, user_msg, bot_resp)
                    total_embedded += 1
                except Exception as e:
                    logger.error(f"Error embedding conversation: {e}")
            
            logger.info(f"Processed {min(i + batch_size, len(conversations))}/{len(conversations)} conversations")
        
        return total_embedded
    
    def get_stats(self) -> Dict:
        """
        Get statistics about the knowledge base
        
        Returns:
            Dictionary with stats
        """
        return {
            "total_conversations": self.collection.count(),
            "embedding_model": "all-MiniLM-L6-v2",
            "vector_dimension": 384,
            "persist_directory": self.persist_directory
        }
    
    def clear_user_knowledge(self, user_id: str) -> int:
        """
        Delete all knowledge for a specific user
        
        Args:
            user_id: User identifier
            
        Returns:
            Number of conversations deleted
        """
        # Get all IDs for this user
        results = self.collection.get(where={"user_id": user_id})
        
        if results['ids']:
            self.collection.delete(ids=results['ids'])
            logger.info(f"Deleted {len(results['ids'])} conversations for user {user_id}")
            return len(results['ids'])
        
        return 0


# Global instance (singleton pattern)
_ml_service_instance = None


def get_ml_service() -> MLKnowledgeService:
    """
    Get or create the ML Knowledge Service instance
    
    Returns:
        MLKnowledgeService instance
    """
    global _ml_service_instance
    
    if _ml_service_instance is None:
        _ml_service_instance = MLKnowledgeService()
    
    return _ml_service_instance

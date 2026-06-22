"""
Batch Training Script for ML Knowledge Base
Processes existing conversations from MongoDB and stores them in ChromaDB
"""

from ml_knowledge_service import get_ml_service
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

def batch_train_knowledge():
    """
    Train ML knowledge base with existing conversations from MongoDB
    """
    print("=" * 60)
    print("ML Knowledge Base - Batch Training")
    print("=" * 60)
    
    # Connect to MongoDB
    try:
        client = MongoClient(os.getenv("MONGO_URI"))
        db = client.get_database("ai_assistant")
        chats_collection = db.get_collection("chats")
        print("✓ Connected to MongoDB")
    except Exception as e:
        print(f"✗ MongoDB connection error: {e}")
        return
    
    # Initialize ML service
    try:
        ml_service = get_ml_service()
        print("✓ ML Knowledge Service initialized")
    except Exception as e:
        print(f"✗ ML Service initialization error: {e}")
        return
    
    # Get current stats
    stats = ml_service.get_stats()
    print(f"✓ Current knowledge base: {stats['total_conversations']} conversations")
    
    # Fetch all conversations from MongoDB
    print("\nFetching conversations from database...")
    try:
        conversations = list(chats_collection.find({}))
        print(f"✓ Found {len(conversations)} conversations in database")
    except Exception as e:
        print(f"✗ Error fetching conversations: {e}")
        return
    
    if not conversations:
        print("\n⚠ No conversations found to train on")
        return
    
    # Process conversations
    print(f"\nProcessing {len(conversations)} conversations...")
    successful = 0
    failed = 0
    
    for conv in tqdm(conversations, desc="Training"):
        try:
            user_id = str(conv.get('user_id', 'unknown'))
            user_msg = conv.get('user_message', '')
            bot_resp = conv.get('bot_response', '')
            
            if user_msg and bot_resp:
                ml_service.store_conversation(
                    user_id=user_id,
                    user_message=user_msg,
                    bot_response=bot_resp
                )
                successful += 1
            else:
                failed += 1
        except Exception as e:
            failed += 1
            print(f"\n✗ Error processing conversation: {e}")
    
    # Final stats
    print("\n" + "=" * 60)
    print("Training Complete!")
    print("=" * 60)
    print(f"✓ Successfully embedded: {successful} conversations")
    print(f"✗ Failed: {failed} conversations")
    
    final_stats = ml_service.get_stats()
    print(f"✓ Total in knowledge base: {final_stats['total_conversations']} conversations")
    print(f"✓ Model: {final_stats['embedding_model']}")
    print(f"✓ Vector dimension: {final_stats['vector_dimension']}")
    print("=" * 60)


if __name__ == "__main__":
    batch_train_knowledge()

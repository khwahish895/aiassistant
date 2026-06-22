
# Admin endpoints for ML Knowledge Management
@app.route('/admin/ml-stats')
@admin_required
def ml_stats():
    """Get ML knowledge base statistics"""
    if not ML_ENABLED:
        return jsonify({'error': 'ML not enabled'}), 503
    
    try:
        ml_service = get_ml_service()
        stats = ml_service.get_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/admin/train-knowledge', methods=['POST'])
@admin_required
def admin_train_knowledge():
    """Batch train ML knowledge base with existing conversations"""
    if not ML_ENABLED:
        return jsonify({'error': 'ML not enabled'}), 503
    
    try:
        ml_service = get_ml_service()
        
        # Fetch all conversations
        conversations = list(chats_collection.find({}))
        
        if not conversations:
            return jsonify({'message': 'No conversations to train on', 'count': 0})
        
        # Process in batches
        successful = 0
        failed = 0
        
        for conv in conversations:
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
                print(f"Error processing conversation: {e}")
        
        return jsonify({
            'success': True,
            'total': len(conversations),
            'successful': successful,
            'failed': failed,
            'stats': ml_service.get_stats()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/clear-knowledge', methods=['POST'])
def clear_user_knowledge():
    """Allow user to delete their personal knowledge"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    if not ML_ENABLED:
        return jsonify({'error': 'ML not enabled'}), 503
    
    try:
        ml_service = get_ml_service()
        user_id = str(session['user_id'])
        
        deleted_count = ml_service.clear_user_knowledge(user_id)
        
        return jsonify({
            'success': True,
            'message': f'Deleted {deleted_count} conversations from knowledge base'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500



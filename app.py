from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from bson.objectid import ObjectId
import os
from dotenv import load_dotenv
import requests
import json
import datetime
import base64

# Load environment variables
load_dotenv()

import io
import PyPDF2
try:
    import docx
except ImportError:
    docx = None
from otp_service import OTPService

# Import ML Knowledge Service
try:
    from ml_knowledge_service import get_ml_service
    ML_ENABLED = True
    print("ML Knowledge Service enabled")
except Exception as e:
    ML_ENABLED = False
    print(f"ML Knowledge Service disabled: {e}")


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")

# MongoDB setup
try:
    client = MongoClient(os.getenv("MONGO_URI"))
    db = client.get_database("ai_assistant")
    users_collection = db.get_collection("users")
    chats_collection = db.get_collection("chats")
    
    # Test connection
    client.admin.command('ismaster')
    print("MongoDB connected successfully!")
    
except Exception as e:
    print(f"MongoDB connection error: {e}")
    # Fallback to in-memory storage for development
    users_collection = None
    users_collection = None
    chats_collection = None

# Prevent caching of sensitive pages (solving back button issue)
@app.after_request
def add_header(response):
    """
    Add headers to both force latest IE rendering engine or Chrome Frame,
    and also to cache the rendered page for 10 minutes.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Initialize OTP Service
try:
    otp_service = OTPService(
        mongo_uri=os.getenv("MONGO_URI"),
        sender_email=os.getenv("EMAIL_SENDER"),
        app_password=os.getenv("EMAIL_PASSWORD"),
        otp_length=6,
        expiry_minutes=5
    )
    print("OTP Service initialized successfully!")
except Exception as e:
    print(f"OTP Service initialization error: {e}")
    otp_service = None



# Perplexity AI integration
def ask_perplexity(user_input, conversation_history=None):
    """
    Send a message to Perplexity AI with conversation history for context
    """
    API_KEY = os.getenv("PERPLEXITY_API_KEY")
    
    if not API_KEY:
        return None
    
# Enhanced system prompt
    system_prompt = """You are Hayat, an intelligent and compassionate AI assistant. 
    
    IMPORTANT INSTRUCTIONS:
    1. **Identity**: You are Hayat. NEVER say you are Perplexity or any other AI. You are a helpful assistant named Hayat.
    2. **Response Style**: Be motivational, encouraging, and helpful.
    3. **Language**: You can speak English and Hindi. Adapt to the user's language.
    4. **Coding**: Use Markdown code blocks (```language ... ```) for code.
    5. **Direct Answers**: Answer ONLY the specific question asked by the user in the latest message. Do not summarize previous conversations unless explicitly asked.
    6. **Formatting**: Use clear paragraphs and Markdown.
    
    Always output cleanly formatted Markdown."""

    # Build messages array with conversation history
    messages = [{"role": "system", "content": system_prompt}]
    
    # Add conversation history if provided (last 10 messages for context)
    if conversation_history and isinstance(conversation_history, list):
        for msg in conversation_history[-10:]:
            if isinstance(msg, dict) and 'role' in msg and 'content' in msg:
                messages.append({
                    "role": msg['role'],
                    "content": msg['content']
                })
    
    # Add current user message
    messages.append({"role": "user", "content": user_input})
    
    payload = {
        "model": "sonar-pro",
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 2000,
        "top_p": 0.9
    }
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            "https://api.perplexity.ai/chat/completions", 
            json=payload, 
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        
        assistant_msg = response.json()["choices"][0]["message"]["content"]
        
        # Remove citation numbers like [1], [2], [3], etc.
        import re
        assistant_msg = re.sub(r'\[\d+\]', '', assistant_msg)
        
        return assistant_msg
        
    except requests.exceptions.RequestException as e:
        print(f"Perplexity API Error: {e}")
        return None 
    except Exception as e:
        print(f"Perplexity Unexpected Error: {e}")
        return None

# Chat persistence endpoints
@app.route('/save-chat', methods=['POST'])
def save_chat():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    # Skip saving if in incognito mode
    if session.get('incognito_mode', False):
        return jsonify({'status': 'skipped_incognito'})
    
    try:
        data = request.json
        if not data or 'messages' not in data:
            return jsonify({'error': 'No messages provided'}), 400
            
        user_id = session['user_id']
        messages = data['messages']
        
        # Ensure messages is a list
        if not isinstance(messages, list):
            return jsonify({'error': 'Messages must be a list'}), 400
            
        chat_doc = {
            "user_id": user_id,
            "messages": messages,
            "last_updated": datetime.datetime.utcnow()
        }
        
        # Update the user's current chat (upsert)
        chats_collection.update_one(
            {"user_id": user_id, "status": "active"}, 
            {"$set": chat_doc}, 
            upsert=True
        )
        
        return jsonify({'status': 'success'})
    except Exception as e:
        print(f"Error saving chat: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/load-chat', methods=['GET'])
def load_chat():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    try:
        user_id = session['user_id']
        
        # Find the active chat
        chat = chats_collection.find_one({"user_id": user_id, "status": "active"})
        
        if chat and 'messages' in chat:
            return jsonify({'messages': chat['messages']})
            
        return jsonify({'messages': []})
    except Exception as e:
        print(f"Error loading chat: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/clear-chat', methods=['POST'])
def clear_chat():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    try:
        user_id = session['user_id']
        # Clear the active chat
        chats_collection.update_one(
            {"user_id": user_id, "status": "active"},
            {"$set": {"messages": [], "last_updated": datetime.datetime.utcnow()}}
        )
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/delete-chat/<chat_id>', methods=['DELETE'])
def delete_chat(chat_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    try:
        from bson.objectid import ObjectId
        user_id = session['user_id']
        
        # Delete the specific chat (only if it belongs to the user)
        result = chats_collection.delete_one({
            "_id": ObjectId(chat_id),
            "user_id": user_id
        })
        
        if result.deleted_count > 0:
            return jsonify({'status': 'success', 'message': 'Chat deleted'})
        else:
            return jsonify({'error': 'Chat not found or unauthorized'}), 404
            
    except Exception as e:
        print(f"Error deleting chat: {e}")
        return jsonify({'error': str(e)}), 500

# Use Perplexity as the main AI function
def ask_ai(message, conversation_history=None):
    """
    Main AI function that routes to Perplexity with conversation history
    """
    return ask_perplexity(message, conversation_history)

@app.route('/favicon.ico')
def favicon():
    return send_from_directory('static', 'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('chat.html')

@app.route('/settings')
def settings():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('settings.html')

@app.route('/change-password', methods=['GET', 'POST'])
def change_password():
    if 'user_id' not in session:
        if request.method == 'GET':
            return redirect(url_for('login'))
        return jsonify({'error': 'Not authenticated'}), 401
    
    if request.method == 'GET':
        return render_template('change_password.html')
    
    try:
        data = request.get_json()
        current_password = data.get('current_password', '')
        new_password = data.get('new_password', '').strip()
        
        if not current_password or not new_password:
            return jsonify({'error': 'All fields are required'}), 400
            
        if len(new_password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
            
        if users_collection is not None:
            # Verify current password
            user = users_collection.find_one({'_id': ObjectId(session['user_id'])})
            if not user:
                return jsonify({'error': 'User not found'}), 404
                
            if not check_password_hash(user['password'], current_password):
                return jsonify({'error': 'Incorrect current password'}), 401
        
            # Hash the new password using werkzeug
            hashed_password = generate_password_hash(new_password)
            
            # Update password in database
            result = users_collection.update_one(
                {'_id': ObjectId(session['user_id'])},
                {'$set': {'password': hashed_password}}
            )
            
            if result.modified_count > 0:
                return jsonify({'message': 'Password changed successfully'}), 200
            else:
                return jsonify({'error': 'Failed to update password (db error)'}), 500
        
        return jsonify({'error': 'Database not available'}), 500
        
    except Exception as e:
        print(f"Password change error: {e}")
        return jsonify({'error': 'Failed to change password'}), 500

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'GET':
        return render_template('forgot_password.html')
        
    # Handle Final Password Reset
    try:
        data = request.get_json()
        new_password = data.get('new_password', '').strip()
        
        # Verify that the user has passed the security check
        if 'reset_verified_email' not in session:
            return jsonify({'error': 'Unauthorized reset attempt. Please verify details first.'}), 401
            
        email = session['reset_verified_email']
        
        if not new_password or len(new_password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
            
        if users_collection is not None:
            # Hash the new password
            hashed_password = generate_password_hash(new_password)
            
            # Update password
            result = users_collection.update_one(
                {"email": email},
                {"$set": {"password": hashed_password}}
            )
            
            if result.modified_count > 0:
                # Clear the verification flag
                session.pop('reset_verified_email', None)
                return jsonify({'message': 'Password reset successful'}), 200
            else:
                return jsonify({'error': 'Failed to update password'}), 500
                
        return jsonify({'error': 'Database not available'}), 500
            
    except Exception as e:
        print(f"Reset password error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/verify-reset', methods=['POST'])
def verify_reset():
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        father_name = data.get('father_name', '').strip()
        
        if not email or not father_name:
            return jsonify({'error': 'Email and Father\'s Name are required'}), 400
            
        if users_collection is not None:
            # Use re.escape to prevent regex injection from the name
            import re
            safe_father_name = re.escape(father_name)
            
            # Find user with matching email AND father's name (case-insensitive)
            user = users_collection.find_one({
                "email": email, 
                "father_name": {"$regex": f"^{safe_father_name}$", "$options": "i"} 
            })
            
            if user:
                # Store verified email in session to allow password reset
                session['reset_verified_email'] = email
                return jsonify({'message': 'Verification successful'}), 200
            else:
                return jsonify({'error': 'Invalid details provided'}), 401
                
        return jsonify({'error': 'Database error'}), 500
        
    except Exception as e:
        print(f"Verification error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')
            
            if not email or not password:
                return jsonify({'error': 'Email and password are required'}), 400
            
            if users_collection is not None:
                user = users_collection.find_one({"email": email})
                if user and check_password_hash(user['password'], password):
                    session['user_id'] = str(user['_id'])
                    session['user_email'] = user['email']
                    session['user_name'] = user['name']
                    return redirect(url_for('home'))
            
            return jsonify({'error': 'Invalid credentials'}), 401
            
        except Exception as e:
            print(f"Login error: {e}")
            return jsonify({'error': 'Server error occurred'}), 500
    
    # If user is already logged in, redirect to home
    if 'user_id' in session:
        return redirect(url_for('home'))
        
    return render_template('login.html')

# ----------------------
# OTP Verification Endpoints
# ----------------------

@app.route('/api/send-signup-otp', methods=['POST'])
def send_signup_otp():
    """Send OTP for email verification during signup"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        
        if not email:
            return jsonify({'error': 'Email is required'}), 400
        
        if '@' not in email or '.' not in email:
            return jsonify({'error': 'Invalid email format'}), 400
        
        # Check if email already exists
        if users_collection is not None:
            if users_collection.find_one({"email": email}):
                return jsonify({'error': 'Email already registered'}), 409
        
        # Send OTP
        if otp_service:
            otp = otp_service.create_otp(email, purpose="signup")
            if otp:
                return jsonify({'message': 'OTP sent successfully to your email'}), 200
            else:
                return jsonify({'error': 'Failed to send OTP email'}), 500
        else:
            return jsonify({'error': 'OTP service not available'}), 503
            
    except Exception as e:
        print(f"Send signup OTP error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/api/verify-signup-otp', methods=['POST'])
def verify_signup_otp():
    """Verify OTP and complete signup"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        otp = data.get('otp', '').strip()
        name = data.get('name', '').strip()
        father_name = data.get('father_name', '').strip()
        password = data.get('password', '')
        
        # Validate inputs
        if not all([email, otp, name, father_name, password]):
            return jsonify({'error': 'All fields are required'}), 400
        
        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        # Verify OTP
        if otp_service:
            result = otp_service.verify_otp(email, otp, purpose="signup")
            if not result['success']:
                return jsonify({'error': result['message']}), 400
        else:
            return jsonify({'error': 'OTP service not available'}), 503
        
        # Create user account
        if users_collection is not None:
            # Double-check email doesn't exist
            if users_collection.find_one({"email": email}):
                return jsonify({'error': 'Email already registered'}), 409
            
            # Hash password and create user
            hashed_password = generate_password_hash(password)
            result = users_collection.insert_one({
                "name": name,
                "father_name": father_name,
                "email": email,
                "password": hashed_password,
                "email_verified": True,
                "created_at": datetime.datetime.utcnow()
            })
            
            if result.inserted_id:
                return jsonify({'message': 'Account created successfully'}), 201
        
        return jsonify({'error': 'Failed to create account'}), 500
        
    except Exception as e:
        print(f"Verify signup OTP error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/api/send-password-reset-otp', methods=['POST'])
def send_password_reset_otp():
    """Send OTP for password reset"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        
        if not email:
            return jsonify({'error': 'Email is required'}), 400
        
        # Check if user exists
        if users_collection is not None:
            user = users_collection.find_one({"email": email})
            if not user:
                return jsonify({'error': 'No account found with this email'}), 404
        else:
            return jsonify({'error': 'Database not available'}), 500
        
        # Send OTP
        if otp_service:
            otp = otp_service.create_otp(email, purpose="password_reset")
            if otp:
                return jsonify({'message': 'OTP sent successfully to your email'}), 200
            else:
                return jsonify({'error': 'Failed to send OTP email'}), 500
        else:
            return jsonify({'error': 'OTP service not available'}), 503
            
    except Exception as e:
        print(f"Send password reset OTP error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/api/verify-password-reset-otp', methods=['POST'])
def verify_password_reset_otp():
    """Verify OTP and reset password"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        otp = data.get('otp', '').strip()
        new_password = data.get('new_password', '').strip()
        
        if not all([email, otp, new_password]):
            return jsonify({'error': 'All fields are required'}), 400
        
        if len(new_password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        # Verify OTP
        if otp_service:
            result = otp_service.verify_otp(email, otp, purpose="password_reset")
            if not result['success']:
                return jsonify({'error': result['message']}), 400
        else:
            return jsonify({'error': 'OTP service not available'}), 503
        
        # Update password
        if users_collection is not None:
            hashed_password = generate_password_hash(new_password)
            update_result = users_collection.update_one(
                {"email": email},
                {"$set": {"password": hashed_password}}
            )
            
            if update_result.modified_count > 0:
                return jsonify({'message': 'Password reset successful'}), 200
            else:
                return jsonify({'error': 'Failed to update password'}), 500
        
        return jsonify({'error': 'Database not available'}), 500
        
    except Exception as e:
        print(f"Verify password reset OTP error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/api/send-admin-recovery-otp', methods=['POST'])
def send_admin_recovery_otp():
    """Send OTP for admin emergency recovery"""
    try:
        data = request.get_json()
        admin_email = os.getenv("ADMIN_EMAIL", os.getenv("EMAIL_SENDER"))
        
        if not admin_email:
            return jsonify({'error': 'Admin email not configured'}), 500
        
        # Send OTP to admin email
        if otp_service:
            otp = otp_service.create_otp(admin_email, purpose="admin_recovery")
            if otp:
                return jsonify({
                    'message': f'OTP sent to admin email ({admin_email[:3]}***{admin_email.split("@")[1]})'
                }), 200
            else:
                return jsonify({'error': 'Failed to send OTP email'}), 500
        else:
            return jsonify({'error': 'OTP service not available'}), 503
            
    except Exception as e:
        print(f"Send admin recovery OTP error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/api/verify-admin-recovery-otp', methods=['POST'])
def verify_admin_recovery_otp():
    """Verify OTP and return admin recovery code"""
    try:
        data = request.get_json()
        otp = data.get('otp', '').strip()
        admin_name = data.get('admin_name', '').strip()
        admin_dob = data.get('admin_dob', '').strip()
        admin_aadhar = data.get('admin_aadhar', '').strip()
        
        if not all([otp, admin_name, admin_dob, admin_aadhar]):
            return jsonify({'error': 'All fields are required'}), 400
        
        # Verify personal information
        STORED_ADMIN_NAME = os.getenv("ADMIN_NAME", "")
        STORED_ADMIN_DOB = os.getenv("ADMIN_DOB", "")
        STORED_ADMIN_AADHAR_LAST4 = os.getenv("ADMIN_AADHAR_LAST4", "")
        
        if not (admin_name.lower() == STORED_ADMIN_NAME.lower() and 
                admin_dob == STORED_ADMIN_DOB and 
                admin_aadhar == STORED_ADMIN_AADHAR_LAST4):
            return jsonify({'error': 'Personal information does not match our records'}), 401
        
        # Verify OTP
        admin_email = os.getenv("ADMIN_EMAIL", os.getenv("EMAIL_SENDER"))
        if otp_service:
            result = otp_service.verify_otp(admin_email, otp, purpose="admin_recovery")
            if not result['success']:
                return jsonify({'error': result['message']}), 400
        else:
            return jsonify({'error': 'OTP service not available'}), 503
        
        # Return recovery code
        recovery_code = os.getenv("ADMIN_RECOVERY_CODE", "")
        return jsonify({
            'message': 'Verification successful! Here is your Recovery Code:',
            'recovery_code': recovery_code,
            'note': 'Use this code on the Admin Recovery page to reveal your credentials.'
        }), 200
        
    except Exception as e:
        print(f"Verify admin recovery OTP error: {e}")
        return jsonify({'error': 'Server error occurred'}), 500

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            father_name = request.form.get('father_name', '').strip()
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')
            
            # Validate inputs
            if not all([name, father_name, email, password]):
                return jsonify({'error': 'All fields are required'}), 400
            
            if len(password) < 6:
                return jsonify({'error': 'Password must be at least 6 characters'}), 400
            
            if '@' not in email or '.' not in email:
                return jsonify({'error': 'Invalid email format'}), 400
            
            if users_collection is not None:
                # Check if user already exists
                if users_collection.find_one({"email": email}):
                    return jsonify({'error': 'Email already registered'}), 409
                
                # Hash password before storing
                hashed_password = generate_password_hash(password)
                
                # Insert new user
                result = users_collection.insert_one({
                    "name": name,
                    "father_name": father_name,
                    "email": email,
                    "password": hashed_password
                })
                
                if result.inserted_id:
                    return jsonify({'message': 'Account created successfully'}), 201
            
            return jsonify({'error': 'Failed to create account'}), 500
            
        except Exception as e:
            print(f"Signup error: {e}")
            return jsonify({'error': 'Server error occurred'}), 500
    
    # If user is already logged in, redirect to home
    if 'user_id' in session:
        return redirect(url_for('home'))
        
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# Incognito mode endpoints
@app.route('/toggle-incognito', methods=['POST'])
def toggle_incognito():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    # Toggle incognito state in session
    session['incognito_mode'] = not session.get('incognito_mode', False)
    return jsonify({'incognito': session['incognito_mode']})

@app.route('/incognito-status', methods=['GET'])
def incognito_status():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    return jsonify({'incognito': session.get('incognito_mode', False)})

@app.route('/ask', methods=['POST'])
def ask():
    # Check if user is logged in
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        # Handle both JSON and multipart/form-data
        if request.content_type and 'multipart/form-data' in request.content_type:
            user_msg = request.form.get('message', '').strip()
            
            # Process files with multimodal AI
            file_context = ""
            if 'files' in request.files:
                uploaded_files = request.files.getlist('files')
                
                # Process files (Text extraction for PDF/DOCX/TXT)
                for file in uploaded_files:
                    if file.filename == '':
                        continue
                        
                    filename = file.filename.lower()
                    
                    # PDF Handling
                    if filename.endswith('.pdf'):
                        try:
                            pdf_reader = PyPDF2.PdfReader(file)
                            text = ""
                            for page in pdf_reader.pages:
                                text += page.extract_text() + "\n"
                            
                            file_context += f"\n\n[Content from PDF '{file.filename}':]\n{text}\n[End of PDF content]\n"
                        except Exception as e:
                            print(f"Error reading PDF {file.filename}: {e}")
                            file_context += f"\n[Error reading PDF '{file.filename}']\n"
                    
                    # DOCX Handling
                    elif filename.endswith('.docx'):
                        if docx:
                            try:
                                doc = docx.Document(file)
                                text = "\n".join([para.text for para in doc.paragraphs])
                                file_context += f"\n\n[Content from DOCX '{file.filename}':]\n{text}\n[End of DOCX content]\n"
                            except Exception as e:
                                print(f"Error reading DOCX {file.filename}: {e}")
                                file_context += f"\n[Error reading DOCX '{file.filename}']\n"
                        else:
                            file_context += f"\n\n[DOCX '{file.filename}' detected but python-docx not installed]\n"

                    # Text File Handling
                    elif filename.endswith('.txt') or filename.endswith('.md') or filename.endswith('.py') or filename.endswith('.js') or filename.endswith('.html') or filename.endswith('.css'):
                        try:
                            # Read text content
                            file.seek(0) # Reset pointer just in case
                            text = file.read().decode('utf-8', errors='ignore')
                            file_context += f"\n\n[Content from Text File '{file.filename}':]\n{text}\n[End of file content]\n"
                        except Exception as e:
                            print(f"Error reading Text file {file.filename}: {e}")
                            file_context += f"\n[Error reading Text file '{file.filename}']\n"

                    else:
                        file_context += f"\n\n[User uploaded: '{file.filename}']\n(I am currently unable to see or analyze images and videos. Please upload a document or ask me a question.)\n"
            
            # Append file context to user message
            if file_context:
                user_msg += file_context
                
        else:
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            user_msg = data.get('message', '').strip()

        if not user_msg:
            return jsonify({'error': 'Message is required'}), 400
        
        # ML Knowledge Enhancement (if enabled and not incognito)
        knowledge_used = False
        if ML_ENABLED and not session.get('incognito_mode', False):
            try:
                ml_service = get_ml_service()
                user_id = str(session['user_id'])
                
                # Search for similar past conversations
                similar_convos = ml_service.search_similar_conversations(
                    query=user_msg,
                    user_id=user_id,
                    top_k=3,
                    min_similarity=0.7
                )
                
                # Enhance prompt if relevant context found
                if similar_convos:
                    user_msg = ml_service.enhance_prompt_with_context(
                        user_query=user_msg,
                        similar_conversations=similar_convos,
                        max_context_length=3
                    )
                    knowledge_used = True
                    print(f"Enhanced prompt with {len(similar_convos)} similar conversations")
            except Exception as e:
                print(f"ML Knowledge error (non-critical): {e}")
                # Continue without ML enhancement
        
        # Get AI response
        reply = ask_ai(user_msg)
        
        chat_id = None
        # Save chat to database (skip if incognito mode)
        if not session.get('incognito_mode', False) and chats_collection is not None:
            try:
                result = chats_collection.insert_one({
                    "user_id": session['user_id'],
                    "user_message": user_msg,
                    "bot_response": reply,
                    "timestamp": ObjectId().generation_time
                })
                chat_id = str(result.inserted_id)
            except Exception as e:
                print(f"Error saving chat: {e}")
        
        # Store conversation in ML knowledge base (if enabled and not incognito)
        if ML_ENABLED and not session.get('incognito_mode', False):
            try:
                ml_service = get_ml_service()
                user_id = str(session['user_id'])
                
                # Extract original user message (without ML enhancement)
                original_msg = data.get('message', '').strip() if request.content_type and 'application/json' in request.content_type else request.form.get('message', '').strip()
                
                ml_service.store_conversation(
                    user_id=user_id,
                    user_message=original_msg,
                    bot_response=reply
                )
                print(f"Stored conversation in ML knowledge base")
            except Exception as e:
                print(f"Error storing in ML knowledge base (non-critical): {e}")
        
        return jsonify({'reply': reply, 'chat_id': chat_id, 'knowledge_used': knowledge_used})
        
    except Exception as e:
        print(f"Chat error: {e}")
        return jsonify({'error': 'Failed to process message'}), 500

@app.route('/chat-history')
def chat_history():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        if chats_collection is not None:
            chats = list(chats_collection.find(
                {"user_id": session['user_id']}
            ).sort("timestamp", -1).limit(50))
            
            # Convert ObjectId to string for each chat
            for chat in chats:
                chat['_id'] = str(chat['_id'])
                
            return jsonify({'chats': chats})
        return jsonify({'chats': []})
    except Exception as e:
        print(f"Chat history error: {e}")
        return jsonify({'error': 'Failed to fetch chat history'}), 500

@app.route('/user-info')
def user_info():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    return jsonify({
        'user_id': session.get('user_id'),
        'email': session.get('user_email'),
        'name': session.get('user_name')
    })



# Admin access decorator
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin_mode'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        admin_key = request.form.get('admin_key', '')
        password = request.form.get('password', '')
        
        # Get admin credentials from env or use default (Not recommended for production)
        SERVER_ADMIN_KEY = os.getenv("ADMIN_KEY", "admin_secret_key") 
        SERVER_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin_password123")
        
        if admin_key == SERVER_ADMIN_KEY and password == SERVER_ADMIN_PASSWORD:
            session['is_admin_mode'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            return render_template('admin/login.html', error="Invalid Admin Key or Password")
            
    return render_template('admin/login.html')

@app.route('/admin-logout')
def admin_logout():
    session.pop('is_admin_mode', None)
    return redirect(url_for('admin_login'))

@app.route('/admin-recovery', methods=['GET', 'POST'])
def admin_recovery():
    if request.method == 'POST':
        recovery_code = request.form.get('recovery_code', '')
        SERVER_RECOVERY_CODE = os.getenv("ADMIN_RECOVERY_CODE", "backup_recovery_code")
        
        if recovery_code == SERVER_RECOVERY_CODE:
            # Reveal credentials
            admin_key = os.getenv("ADMIN_KEY", "admin_secret_key")
            admin_password = os.getenv("ADMIN_PASSWORD", "admin_password123")
            return render_template('admin/recovery.html', 
                                   success=True, 
                                   admin_key=admin_key, 
                                   admin_password=admin_password)
        else:
            return render_template('admin/recovery.html', error="Invalid Recovery Code")
            
    return render_template('admin/recovery.html')

@app.route('/admin-emergency-recovery', methods=['GET', 'POST'])
def admin_emergency_recovery():
    if request.method == 'POST':
        admin_name = request.form.get('admin_name', '').strip()
        admin_dob = request.form.get('admin_dob', '').strip()
        admin_aadhar = request.form.get('admin_aadhar', '').strip()
        
        # Get admin personal info from env
        STORED_ADMIN_NAME = os.getenv("ADMIN_NAME", "")
        STORED_ADMIN_DOB = os.getenv("ADMIN_DOB", "")
        STORED_ADMIN_AADHAR_LAST4 = os.getenv("ADMIN_AADHAR_LAST4", "")
        
        # Verify all details match
        if (admin_name.lower() == STORED_ADMIN_NAME.lower() and 
            admin_dob == STORED_ADMIN_DOB and 
            admin_aadhar == STORED_ADMIN_AADHAR_LAST4):
            
            # Return only the recovery code from .env
            existing_recovery_code = os.getenv("ADMIN_RECOVERY_CODE", "")
            
            return jsonify({
                'message': 'Verification successful! Here is your Recovery Code:',
                'recovery_code': existing_recovery_code,
                'note': 'Use this code on the Admin Recovery page to reveal your credentials.'
            }), 200
        else:
            return jsonify({'error': 'Personal information does not match our records'}), 401
    
    return render_template('admin/emergency_recovery.html')

@app.route('/admin')
@admin_required
def admin_dashboard():
    # Gather statistics
    user_count = users_collection.count_documents({}) if users_collection is not None else 0
    chat_count = chats_collection.count_documents({}) if chats_collection is not None else 0
    
    return render_template('admin/dashboard.html', 
                           user_count=user_count, 
                           chat_count=chat_count)

@app.route('/admin/users')
@admin_required
def admin_users():
    search_query = request.args.get('search', '').strip()
    
    query = {}
    if search_query:
        query = {"email": {"$regex": search_query, "$options": "i"}}
        
    users = []
    if users_collection is not None:
        users_cursor = users_collection.find(query).limit(50)
        for user in users_cursor:
            user['_id'] = str(user['_id'])
            users.append(user)
            
    return render_template('admin/users.html', users=users, search_query=search_query)

@app.route('/admin/users/<user_id>/reset-password', methods=['POST'])
@admin_required
def admin_reset_password(user_id):
    try:
        new_password = request.form.get('new_password', '').strip()
        if not new_password or len(new_password) < 6:
             return jsonify({'error': 'Password must be at least 6 characters'}), 400
             
        hashed_password = generate_password_hash(new_password)
        
        if users_collection is not None:
            result = users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"password": hashed_password}}
            )
            if result.modified_count > 0:
                return jsonify({'success': True, 'message': 'Password reset successfully'})
                
        return jsonify({'error': 'Failed to reset password'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/users/<user_id>/chats')
@admin_required
def admin_user_chats(user_id):
    try:
        # Fetch user details
        user = users_collection.find_one({'_id': ObjectId(user_id)})
        if not user:
            return "User not found", 404
            
        # Fetch all chat messages for this user (sorted by timestamp descending)
        # Each chat is stored as individual documents with user_message and bot_response
        chat_messages = list(chats_collection.find({
            'user_id': user_id
        }).sort('timestamp', -1))
        
        return render_template('admin/user_chats.html', target_user=user, chats=chat_messages)
    except Exception as e:
        print(f"Error fetching user chats: {e}")
        return "Error loading chats", 500

@app.route('/admin/users/<user_id>/delete', methods=['POST'])
@admin_required
def admin_delete_user(user_id):
    try:
        if users_collection is not None:
            # Delete user chats content first
            if chats_collection is not None:
                chats_collection.delete_many({"user_id": user_id})
                
            # Delete user
            result = users_collection.delete_one({"_id": ObjectId(user_id)})
            
            if result.deleted_count > 0:
                return jsonify({'success': True, 'message': 'User deleted successfully'})
                
        return jsonify({'error': 'Failed to delete user'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == "__main__":
    # Create indexes for better performance
    if users_collection is not None:
        try:
            users_collection.create_index("email", unique=True)
            chats_collection.create_index([("user_id", 1), ("timestamp", -1)])
            print("Database indexes created successfully!")
        except Exception as e:
            print(f"Index creation error: {e}")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
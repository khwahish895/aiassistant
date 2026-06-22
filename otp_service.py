"""
OTP Service Module
Handles OTP generation, email sending, storage, and verification
"""
import secrets
import smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta
from pymongo import MongoClient
import os
import logging

logger = logging.getLogger(__name__)

class OTPService:
    """Service for managing OTP operations"""
    
    def __init__(self, mongo_uri, sender_email, app_password, otp_length=6, expiry_minutes=5):
        """
        Initialize OTP Service
        
        Args:
            mongo_uri: MongoDB connection string
            sender_email: Email address to send OTPs from
            app_password: Email app password
            otp_length: Length of OTP code (default: 6)
            expiry_minutes: OTP expiry time in minutes (default: 5)
        """
        self.sender_email = sender_email
        self.app_password = app_password
        self.otp_length = otp_length
        self.expiry_minutes = expiry_minutes
        
        # Initialize database connection
        try:
            self.client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
            self.db = self.client["ai_assistant"]
            self.otp_collection = self.db["otp_codes"]
            
            # Create indexes for automatic expiry and email lookup
            self.otp_collection.create_index("expiry", expireAfterSeconds=0)
            self.otp_collection.create_index("email")
            logger.info("OTP Service initialized successfully")
        except Exception as e:
            logger.error(f"OTP Service database connection failed: {e}")
            raise
    
    def generate_otp(self):
        """Generate cryptographically secure OTP"""
        return ''.join(secrets.choice('0123456789') for _ in range(self.otp_length))
    
    def send_email(self, receiver, otp, purpose="verification"):
        """
        Send OTP via email
        
        Args:
            receiver: Email address to send to
            otp: OTP code to send
            purpose: Purpose of OTP (e.g., "verification", "password reset", "admin recovery")
        
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            msg = EmailMessage()
            
            # Customize subject and content based on purpose
            if purpose == "signup":
                msg["Subject"] = "Verify Your Email - Hayat AI Assistant"
                msg.set_content(f"""
Hello!

Thank you for signing up for Hayat AI Assistant.

Your verification code is: {otp}

This code will expire in {self.expiry_minutes} minutes.

If you didn't request this code, please ignore this email.

Best regards,
Hayat AI Assistant Team
                """)
            elif purpose == "password_reset":
                msg["Subject"] = "Password Reset Code - Hayat AI Assistant"
                msg.set_content(f"""
Hello!

You requested to reset your password for Hayat AI Assistant.

Your password reset code is: {otp}

This code will expire in {self.expiry_minutes} minutes.

If you didn't request this code, please ignore this email and your password will remain unchanged.

Best regards,
Hayat AI Assistant Team
                """)
            elif purpose == "admin_recovery":
                msg["Subject"] = "Admin Recovery Code - Hayat AI Assistant"
                msg.set_content(f"""
Hello Admin,

You requested admin account recovery for Hayat AI Assistant.

Your verification code is: {otp}

This code will expire in {self.expiry_minutes} minutes.

If you didn't request this code, please secure your admin account immediately.

Best regards,
Hayat AI Assistant System
                """)
            else:
                msg["Subject"] = "Your Verification Code"
                msg.set_content(f"Your OTP is {otp}. Valid for {self.expiry_minutes} minutes.")
            
            msg["From"] = self.sender_email
            msg["To"] = receiver
            
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(self.sender_email, self.app_password)
                server.send_message(msg)
            
            logger.info(f"OTP email sent to {receiver} for {purpose}")
            return True
        except Exception as e:
            logger.error(f"Email send failed for {receiver}: {str(e)}")
            return False
    
    def create_otp(self, email, purpose="verification"):
        """
        Generate and store OTP for an email
        
        Args:
            email: Email address to create OTP for
            purpose: Purpose of OTP
        
        Returns:
            str: Generated OTP code, or None if failed
        """
        try:
            email = email.strip().lower()
            otp = self.generate_otp()
            expiry = datetime.utcnow() + timedelta(minutes=self.expiry_minutes)
            
            # Delete any existing OTPs for this email and purpose
            self.otp_collection.delete_many({"email": email, "purpose": purpose})
            
            # Insert new OTP
            self.otp_collection.insert_one({
                "email": email,
                "otp": otp,
                "purpose": purpose,
                "expiry": expiry,
                "created_at": datetime.utcnow()
            })
            
            # Send email
            if self.send_email(email, otp, purpose):
                logger.info(f"OTP created and sent for {email} ({purpose})")
                return otp
            else:
                # Clean up if email failed
                self.otp_collection.delete_many({"email": email, "purpose": purpose})
                return None
                
        except Exception as e:
            logger.error(f"Error creating OTP for {email}: {str(e)}")
            return None
    
    def verify_otp(self, email, otp, purpose="verification"):
        """
        Verify OTP for an email
        
        Args:
            email: Email address to verify
            otp: OTP code to verify
            purpose: Purpose of OTP
        
        Returns:
            dict: {"success": bool, "message": str}
        """
        try:
            email = email.strip().lower()
            otp = otp.strip()
            
            # Find OTP record
            record = self.otp_collection.find_one({
                "email": email,
                "purpose": purpose
            })
            
            if not record:
                return {"success": False, "message": "No OTP found for this email"}
            
            # Check expiry
            if datetime.utcnow() > record["expiry"]:
                self.otp_collection.delete_one({"email": email, "purpose": purpose})
                return {"success": False, "message": "OTP has expired"}
            
            # Verify OTP
            if otp == record["otp"]:
                # Delete OTP after successful verification
                self.otp_collection.delete_one({"email": email, "purpose": purpose})
                logger.info(f"OTP verified successfully for {email} ({purpose})")
                return {"success": True, "message": "OTP verified successfully"}
            else:
                return {"success": False, "message": "Invalid OTP"}
                
        except Exception as e:
            logger.error(f"Error verifying OTP for {email}: {str(e)}")
            return {"success": False, "message": "Server error occurred"}
    
    def cleanup_expired(self):
        """Manually cleanup expired OTPs (MongoDB TTL index handles this automatically)"""
        try:
            result = self.otp_collection.delete_many({
                "expiry": {"$lt": datetime.utcnow()}
            })
            logger.info(f"Cleaned up {result.deleted_count} expired OTPs")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error cleaning up expired OTPs: {str(e)}")
            return 0

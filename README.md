# 🤖 AI Assistant with Voice & Chat

> **Your intelligent, voice-enabled companion for coding, writing, and creative tasks.**

A state-of-the-art AI Assistant web application built with **Flask (Python)** and **MongoDB**. It combines a sleek, modern chat interface with powerful voice interaction capabilities, secure authentication, and a robust backend.

![AI Assistant Banner](static/Assistant.png)

## ✨ Key Highlights

*   **🎙️ Dual Voice Modes**: Standard "Push-to-Talk" for quick queries and an experimental "Conversation Mode" for hands-free interaction.
*   **🧠 Intelligent Context**: Remembers your conversation history to provide relevant, context-aware responses (powered by Perplexity AI).
*   **🎨 Premium UI/UX**: Designed with a clean, glassmorphism-inspired aesthetic, smooth animations, and a responsive layout that works on all devices.
*   **🔒 Enterprise-Grade Security**: Features secure session management, hashed passwords, and a strictly validated password reset flow.

---

## 🚀 Features & Capabilities

### 🗣️ Voice & Audio Interaction
*   **Voice-to-Text**: Click the microphone icon to dictate your messages instead of typing.
*   **Text-to-Speech (TTS)**: Listen to the assistant's responses with a single click.
*   **Sound Feedback**: Subtle audio cues (beeps) confirm when a response is received, keeping you in the loop without looking at the screen.
*   **Auto-Stop**: Intelligent silence detection stops recording automatically when you finish speaking.

### 💬 Smart Chat Interface
*   **Code Intelligence**: Automatically detects and highlights code snippets in over 50 programming languages (Python, JavaScript, C++, etc.).
*   **Markdown Support**: Renders rich text, tables, lists, and headers beautifully.
*   **Copy-to-Clipboard**: One-click copy for code blocks and messages.
*   **Bot Avatars**: Animated "Thinking..." status lets you know when the AI is processing.

### ⚙️ Personalization (Settings)
*   **Theme Engine**: Switch between a bright, clean **Light Mode** and a sleek, eye-friendly **Dark Mode**.
*   **Font Controls**: Adjust text size (Small/Medium/Large) for better readability.
*   **Behavior Toggles**:
    *   **Auto-Scroll**: Keep the latest message in view.
    *   **Sound Notifications**: Enable/Disable audio feedback.
    *   **Enter to Send**: Choose between `Enter` or `Ctrl+Enter` to send messages.

---

## 📖 User Guide

### **Getting Started**
1.  **Sign Up**: Create a secure account using your Name, Father's Name (for identity recovery), Email, and Password.
2.  **Login**: Access your personal chat workspace.
3.  **Start Chatting**: Type a message or use the Voice button.

### **Keyboard Shortcuts**
| Key Combination | Action |
| :--- | :--- |
| `Enter` | Send Message (if enabled) |
| `Shift + Enter` | Insert new line |
| `Esc` | Close Settings/Sidebar |

### **Password Recovery**
If you forget your password, use the **Forgot Password** link. You will need to verify your identity by providing your registered **Email** and **Father's Name**. Once verified, the interface will shake and unlock the "Set New Password" fields.

---

## 🛠️ Technical Architecture

### **Backend Stack**
*   **Language**: Python 3.9+
*   **Framework**: Flask (Microframework)
*   **Database**: MongoDB (NoSQL)
*   **Authentication**: Werkzeug Security (PBKDF2 hashing) + Flask Sessions
*   **API Integration**: Perplexity API (Sonar Pro Model)

### **Frontend Stack**
*   **Structure**: HTML5 (Semantic)
*   **Styling**: CCS3 (Variables, Flexbox, Grid, Animations)
*   **Logic**: Vanilla JavaScript (ES6+, Async/Await)
*   **Libraries**:
    *   `marked.js` (Markdown parsing)
    *   `highlight.js` (Code syntax highlighting)
    *   `DOMPurify` (XSS Sanitization)

### **Key API Endpoints**
| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/ask` | `POST` | Processes user message & history, returns AI response. |
| `/verify-reset` | `POST` | Verifies identity for password reset (Step 1). |
| `/forgot-password` | `POST` | Resets password after verification (Step 2). |
| `/save-chat` | `POST` | Persists conversation history to MongoDB. |

---

## 📂 Project Structure

```text
my-ai-vscode-assistant/
├── app.py                 # Core application server
├── clean_app.py           # Maintenance script
├── .env                   # Environment secrets (API Keys, DB URI)
├── requirements.txt       # Python dependencies
├── templates/             # HTML Views
│   ├── chat.html          # Main Chat Interface
│   ├── login.html         # Auth Pages
│   └── ...
└── static/
    ├── css/
    │   └── chat.css       # Global Styles & Themes
    ├── js/
    │   └── chat.js        # Frontend Controller
    └── Assistant.png      # Branding Assets
```

## � Roadmap & Future Plans

*   [ ] **File Upload**: Analyze PDF and text documents.
*   [ ] **Multi-Language Support**: Full UI translation (Hindi/English).
*   [ ] **Voice Cloning**: Custom AI voices.
*   [ ] **PWA Support**: Install as a mobile app.

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:
1.  Fork the repository.
2.  Create a feature branch (`git checkout -b feature/AmazingFeature`).
3.  Commit your changes (`git commit -m 'Add some AmazingFeature'`).
4.  Push to the branch (`git push origin feature/AmazingFeature`).
5.  Open a Pull Request.

---
*Built with ❤️ by Hayat's AI Team*

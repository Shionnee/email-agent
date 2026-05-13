# 📧 AI Email Agent (Google ADK + Gmail API)

An AI-powered email assistant built with the **Google Agent Development Kit (ADK)** and **Gemini 2.5 Flash**. Chat naturally to read, search, send, reply, draft, and organise your Gmail — all from one interface.

## ✨ Features

| Tool | Description |
|---|---|
| `list_recent_emails` | Browse your inbox or search with Gmail query syntax |
| `read_email_content` | Read the full body of any email |
| `send_email` | Compose and send a new message |
| `reply_to_email` | Reply within an existing thread |
| `create_draft` | Save a draft for review before sending |
| `mark_as_read` | Clear unread flags |
| `delete_email` | Move emails to Trash (recoverable) |

## 🏗️ Project Structure

```
email-agent/
├── .gitignore
├── credentials.json        ← Your Google Cloud OAuth credentials (not tracked)
├── token.json              ← Auto-generated after first login (not tracked)
├── requirements.txt
├── README.md
└── email_agent/
    ├── __init__.py
    ├── .env                ← Gemini API key (not tracked)
    ├── agent.py            ← Root agent definition + instructions
    └── tools.py            ← Gmail authentication + 7 tool functions
```

## 🚀 Setup

### 1. Google Cloud Configuration

1. Go to the [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select an existing one)
3. Enable the **Gmail API** from the [API Library](https://console.cloud.google.com/apis/library/gmail.googleapis.com)
4. Configure the **OAuth Consent Screen**:
   - Choose **External** user type
   - Fill in the required fields
   - Add your Gmail address under **Test Users**
5. Create **OAuth Credentials**:
   - Go to [Credentials](https://console.cloud.google.com/apis/credentials)
   - Click **+ CREATE CREDENTIALS** → **OAuth client ID**
   - Application type: **Desktop app**
   - Download the JSON and save it as `credentials.json` in the project root

### 2. Local Setup

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/email-agent.git
cd email-agent

# Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows PowerShell
# source venv/bin/activate          # macOS / Linux

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Variables

Copy the example file and fill in your Gemini API key:

```bash
cp email_agent/.env.example email_agent/.env
```

Then edit `email_agent/.env` and replace `your_gemini_api_key_here` with your actual key from [Google AI Studio](https://aistudio.google.com/apikey).

### 4. Run the Agent

```bash
# Web UI (recommended)
adk web

# Terminal mode
adk run email_agent
```

On first run, a browser window will open asking you to **choose a Gmail account** and grant permissions. After authorising, a `token.json` file is saved locally so you won't need to log in again.

## 💬 Example Prompts

- *"Show me my 5 most recent emails"*
- *"Search for emails from Google"*
- *"Read the full content of email ID abc123"*
- *"Draft a reply to that email saying I'm interested"*
- *"Send an email to friend@gmail.com with subject Hello"*
- *"Mark that email as read"*
- *"Delete the spam email"*

## 🔒 Security

- **OAuth 2.0**: Uses Google's official authentication — your password is never stored
- **Local tokens**: `token.json` and `credentials.json` are gitignored and never leave your machine
- **Scoped access**: Only requests `gmail.modify` permission (read, send, label — no permanent delete)
- **Trash, not delete**: The `delete_email` tool moves to Trash, which is recoverable for 30 days

## 🛠️ Built With

- [Google ADK](https://google.github.io/adk-docs/) — Agent Development Kit
- [Gemini 2.5 Flash](https://ai.google.dev/) — LLM backbone
- [Gmail API](https://developers.google.com/gmail/api) — Email operations
- Python 3.10+

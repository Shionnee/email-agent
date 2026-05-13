import base64
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


# ─── Configuration ────────────────────────────────────────────────────────────

# Full Gmail access: read, send, modify labels, trash.
# If you change this scope, delete token.json to force re-authentication.
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']

# Anchor paths to the project root (one level above email_agent/).
_PROJECT_ROOT  = Path(__file__).resolve().parent.parent
_TOKEN_PATH    = _PROJECT_ROOT / 'token.json'
_CREDS_PATH    = _PROJECT_ROOT / 'credentials.json'


# ─── Authentication ───────────────────────────────────────────────────────────

def get_gmail_service():
    """
    Authenticates with Google and returns a Gmail API service object.

    On first run, opens a browser window where the user can choose which
    Gmail account to authorise. The resulting token is saved to token.json
    so future runs don't require re-authentication.
    """
    creds = None

    # 1. Try loading an existing token
    if _TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(_TOKEN_PATH), SCOPES)

    # 2. If no valid token, authenticate
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not _CREDS_PATH.exists():
                raise FileNotFoundError(
                    f"credentials.json not found at {_CREDS_PATH}. "
                    "Download it from the Google Cloud Console and "
                    "place it in the project root directory."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(_CREDS_PATH), SCOPES
            )
            # prompt='select_account' forces the Google account chooser
            # so the user can pick which Gmail to connect.
            creds = flow.run_local_server(port=0, prompt='select_account')

        # 3. Save token for next time
        _TOKEN_PATH.write_text(creds.to_json())

    return build('gmail', 'v1', credentials=creds)


# ─── Private Helpers ──────────────────────────────────────────────────────────

def _build_raw_message(
    to: str,
    subject: str,
    body: str,
    thread_id: str = None,
    message_id: str = None,
) -> dict:
    """
    Builds a base64-encoded MIME email and returns it as a dict
    ready for the Gmail API (with optional threadId for replies).
    """
    msg = MIMEMultipart()
    msg['to'] = to
    msg['subject'] = subject

    # Threading headers — keep replies in the same conversation
    if message_id:
        msg['In-Reply-To'] = message_id
        msg['References'] = message_id

    msg.attach(MIMEText(body, 'plain'))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode('utf-8')
    payload = {'raw': raw}
    if thread_id:
        payload['threadId'] = thread_id
    return payload


def _decode_body(part: dict) -> str:
    """Decodes a single base64url-encoded MIME body part."""
    data = part.get('body', {}).get('data')
    if data:
        return base64.urlsafe_b64decode(data).decode('utf-8', errors='replace')
    return ''


def _extract_body(payload: dict) -> str:
    """
    Walks the MIME tree of an email payload and extracts the body.
    Prefers text/plain; falls back to text/html if no plain text exists.
    """
    parts = [payload]
    plain, html = '', ''

    while parts:
        part = parts.pop()
        if 'parts' in part:
            parts.extend(part['parts'])

        mime = part.get('mimeType', '')
        if mime == 'text/plain':
            plain += _decode_body(part)
        elif mime == 'text/html' and not plain:
            html += _decode_body(part)

    return plain or html


# ─── Public Tools (exposed to the agent) ──────────────────────────────────────

def list_recent_emails(query: str = '', max_results: int = 5) -> str:
    """
    Lists emails from the inbox with optional Gmail search filtering.

    Args:
        query:       Gmail search query (e.g. 'from:boss@work.com', 'is:unread',
                     'has:attachment', 'after:2024/01/01'). Leave blank for recent emails.
        max_results: Maximum number of emails to return (default 5).

    Returns:
        A formatted list showing each email's ID, read status, sender, date,
        subject, and a short snippet.
    """
    try:
        service = get_gmail_service()
        results = service.users().messages().list(
            userId='me', q=query, maxResults=max_results
        ).execute()

        messages = results.get('messages', [])
        if not messages:
            return "No emails found matching the criteria."

        summaries = []
        for msg in messages:
            detail = service.users().messages().get(
                userId='me', id=msg['id'], format='metadata',
                metadataHeaders=['From', 'Subject', 'Date']
            ).execute()

            headers = {
                h['name'].lower(): h['value']
                for h in detail['payload']['headers']
            }
            label_ids = detail.get('labelIds', [])
            status = '🔵 UNREAD' if 'UNREAD' in label_ids else '✅ READ'

            summaries.append(
                f"ID: {msg['id']}\n"
                f"Status: {status}\n"
                f"From: {headers.get('from', 'Unknown')}\n"
                f"Date: {headers.get('date', 'Unknown')}\n"
                f"Subject: {headers.get('subject', 'No Subject')}\n"
                f"Snippet: {detail.get('snippet', '')}"
            )

        return "\n\n---\n\n".join(summaries)
    except Exception as e:
        return f"Error listing emails: {str(e)}"


def read_email_content(email_id: str) -> str:
    """
    Reads the full body of a specific email by its ID.

    Args:
        email_id: The unique ID of the email (shown by list_recent_emails).

    Returns:
        The full text content of the email. Prefers plain text; falls back
        to HTML content if no plain text is available.
    """
    try:
        service = get_gmail_service()
        message = service.users().messages().get(
            userId='me', id=email_id, format='full'
        ).execute()

        body = _extract_body(message['payload'])
        if not body:
            body = message.get('snippet', 'No readable content found.')
        return body
    except Exception as e:
        return f"Error reading email {email_id}: {str(e)}"


def send_email(to: str, subject: str, body: str) -> str:
    """
    Sends a new email to the specified recipient.

    Args:
        to:      The recipient's email address.
        subject: The subject line.
        body:    The plain-text body of the email.

    Returns:
        A confirmation message.
    """
    try:
        service = get_gmail_service()
        payload = _build_raw_message(to, subject, body)
        service.users().messages().send(userId='me', body=payload).execute()
        return f"Email sent successfully to {to} with subject: '{subject}'"
    except Exception as e:
        return f"Error sending email: {str(e)}"


def reply_to_email(email_id: str, body: str) -> str:
    """
    Replies to an existing email, keeping the reply inside the original thread.

    Args:
        email_id: The ID of the email to reply to.
        body:     The plain-text reply content.

    Returns:
        A confirmation message.
    """
    try:
        service = get_gmail_service()

        # Fetch the original email's metadata
        original = service.users().messages().get(
            userId='me', id=email_id, format='metadata',
            metadataHeaders=['From', 'Subject', 'Message-ID']
        ).execute()

        headers = {
            h['name'].lower(): h['value']
            for h in original['payload']['headers']
        }
        thread_id  = original['threadId']
        to         = headers.get('from', '')
        subject    = headers.get('subject', '')
        message_id = headers.get('message-id', '')

        # Add "Re:" prefix if not already present
        if not subject.lower().startswith('re:'):
            subject = f"Re: {subject}"

        payload = _build_raw_message(to, subject, body, thread_id, message_id)
        service.users().messages().send(userId='me', body=payload).execute()
        return f"Reply sent successfully to '{to}' in thread {thread_id}."
    except Exception as e:
        return f"Error replying to email {email_id}: {str(e)}"


def create_draft(to: str, subject: str, body: str) -> str:
    """
    Saves an email as a draft in Gmail without sending it.
    The user can review and edit the draft in Gmail before sending.

    Args:
        to:      Recipient email address.
        subject: Email subject line.
        body:    Email body text.

    Returns:
        Confirmation message with the draft ID.
    """
    try:
        service = get_gmail_service()
        payload = _build_raw_message(to, subject, body)
        draft = service.users().drafts().create(
            userId='me',
            body={'message': payload}
        ).execute()
        return f"Draft saved successfully. Draft ID: {draft['id']}"
    except Exception as e:
        return f"Error creating draft: {str(e)}"


def mark_as_read(email_id: str) -> str:
    """
    Marks an email as read by removing the 'UNREAD' label.

    Args:
        email_id: The ID of the email to mark as read.

    Returns:
        A confirmation message.
    """
    try:
        service = get_gmail_service()
        service.users().messages().modify(
            userId='me', id=email_id,
            body={'removeLabelIds': ['UNREAD']}
        ).execute()
        return f"Email {email_id} marked as read."
    except Exception as e:
        return f"Error marking email as read: {str(e)}"


def delete_email(email_id: str) -> str:
    """
    Moves an email to the Gmail Trash. This is recoverable — the email
    is NOT permanently deleted and can be restored from Trash.

    Args:
        email_id: The ID of the email to trash.

    Returns:
        A confirmation message.
    """
    try:
        service = get_gmail_service()
        service.users().messages().trash(userId='me', id=email_id).execute()
        return f"Email {email_id} has been moved to Trash."
    except Exception as e:
        return f"Error deleting email {email_id}: {str(e)}"

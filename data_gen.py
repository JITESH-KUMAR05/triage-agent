import sqlite3
import random
import uuid
from faker import Faker
from typing import List, Dict, Any

fake = Faker()

def create_schema(conn: sqlite3.Connection):
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS emails (
            id TEXT PRIMARY KEY,
            sender TEXT,
            subject TEXT,
            body TEXT,
            gold_category TEXT,
            gold_summary TEXT,
            thread_id TEXT,
            needs_reply BOOLEAN,
            is_archived BOOLEAN DEFAULT FALSE,
            current_category TEXT,
            draft_reply TEXT,
            forwarded_to TEXT,
            is_read BOOLEAN DEFAULT FALSE
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS actions_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type TEXT,
            email_id TEXT,
            details TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()

def generate_urgent_email() -> Dict[str, Any]:
    subject = fake.sentence(nb_words=6, variable_nb_words=True)
    body = fake.paragraph(nb_sentences=5) + " Please resolve this immediately!"
    return {
        "sender": fake.email(),
        "subject": f"URGENT: {subject}",
        "body": body,
        "gold_category": "urgent",
        "gold_summary": "Urgent request requiring immediate attention.",
        "needs_reply": True
    }

def generate_spam_email() -> Dict[str, Any]:
    return {
        "sender": fake.email(),
        "subject": "You won a lottery!",
        "body": "Click here to claim your prize! " + fake.text(),
        "gold_category": "spam",
        "gold_summary": "Spam email about winning a lottery.",
        "needs_reply": False
    }

def generate_normal_email() -> Dict[str, Any]:
    return {
        "sender": fake.email(),
        "subject": fake.sentence(),
        "body": fake.text(),
        "gold_category": "normal",
        "gold_summary": "Normal conversation or update.",
        "needs_reply": random.choice([True, False])
    }

def generate_thread(num_emails=3) -> List[Dict[str, Any]]:
    thread_id = str(uuid.uuid4())
    sender1 = fake.email()
    sender2 = fake.email()
    subject = fake.sentence()
    
    emails = []
    for i in range(num_emails):
        sender = sender1 if i % 2 == 0 else sender2
        emails.append({
            "sender": sender,
            "subject": f"Re: {subject}" if i > 0 else subject,
            "body": fake.text(),
            "gold_category": "normal",
            "gold_summary": f"Discussion about {subject}",
            "thread_id": thread_id,
            "needs_reply": i == num_emails - 1  # Only last needs reply
        })
    return emails

def seed_database(db_path: str, task_id: str, num_emails: int = 50):
    conn = sqlite3.connect(db_path)
    create_schema(conn)
    
    cursor = conn.cursor()
    cursor.execute("DELETE FROM emails")
    cursor.execute("DELETE FROM actions_log")
    
    emails_to_insert = []
    
    if task_id == "easy":
        # Mostly simple classification
        for _ in range(num_emails):
            choice = random.random()
            if choice < 0.2:
                emails_to_insert.append(generate_urgent_email())
            elif choice < 0.5:
                emails_to_insert.append(generate_spam_email())
            else:
                emails_to_insert.append(generate_normal_email())
                
    elif task_id == "medium":
        # Requires summarizing
        for _ in range(num_emails):
            emails_to_insert.append(generate_normal_email())
            
    elif task_id == "hard":
        # Threads
        while len(emails_to_insert) < num_emails:
            if random.random() < 0.3:
                thread = generate_thread(random.randint(2, 4))
                emails_to_insert.extend(thread)
            else:
                emails_to_insert.append(generate_normal_email())
                
    # Truncate if we overshot due to threads
    emails_to_insert = emails_to_insert[:num_emails]
    
    for email in emails_to_insert:
        email["id"] = str(uuid.uuid4())
        cursor.execute('''
            INSERT INTO emails (id, sender, subject, body, gold_category, gold_summary, thread_id, needs_reply)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            email["id"], email["sender"], email["subject"], email["body"],
            email["gold_category"], email["gold_summary"], email.get("thread_id"), email["needs_reply"]
        ))
        
    conn.commit()
    conn.close()

if __name__ == "__main__":
    seed_database("emails.db", "easy", 20)
    print("Database seeded for 'easy' task.")

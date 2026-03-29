import sqlite3
from typing import Dict, Any
from rouge_score import rouge_scorer

def _get_emails(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM emails")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def grade_easy(db_path: str) -> float:
    """Easy Grader: Binary urgent/non-urgent sort (% correct labels)."""
    emails = _get_emails(db_path)
    if not emails:
        return 0.0
        
    correct = 0
    total = len(emails)
    
    for email in emails:
        gold = (email.get("gold_category") or "").lower()
        pred = (email.get("current_category") or "").lower()
        if gold == pred:
            correct += 1
            
    return float(correct) / total

def grade_medium(db_path: str) -> float:
    """Medium Grader: Draft summaries (semantic match to gold via ROUGE-L)."""
    emails = _get_emails(db_path)
    scorer = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=True)
    
    scores = []
    for email in emails:
        # Only evaluate on emails that actually needed replies to prevent padding scores
        if email.get("needs_reply", False):
            gold_summary = email.get("gold_summary", "")
            draft_reply = email.get("draft_reply", "")
            
            if not draft_reply:
                scores.append(0.0)
            else:
                rouge_out = scorer.score(gold_summary, draft_reply)
                # Cap rouge-L recall/f1 as the score (between 0.0 and 1.0)
                scores.append(rouge_out['rougeL'].fmeasure)
                
    if not scores:
        return 0.0
    return sum(scores) / len(scores)

def grade_hard(db_path: str) -> float:
    """Hard Grader: Chain classify+draft+forward for threaded convos."""
    emails = _get_emails(db_path)
    
    # Group by threads
    threads = {}
    for email in emails:
        t_id = email.get("thread_id")
        if t_id:
            if t_id not in threads:
                threads[t_id] = []
            threads[t_id].append(email)
            
    if not threads:
        # Fallback if no threads generated, just grade as easy + medium combined
        return (grade_easy(db_path) + grade_medium(db_path)) / 2.0
        
    resolved_threads = 0
    for t_id, thread_emails in threads.items():
        # A thread is considered resolved if the terminal email (needs_reply=True)
        # has a draft reply AND is archived/forwarded.
        terminal_emails = [e for e in thread_emails if e.get("needs_reply", False)]
        
        if not terminal_emails:
            resolved_threads += 1
            continue
            
        is_resolved = True
        for e in terminal_emails:
            # Must be drafted and forwarded/archived
            if not e.get("draft_reply") or not e.get("is_archived"):
                is_resolved = False
                break
                
        if is_resolved:
            resolved_threads += 1
            
    return float(resolved_threads) / len(threads)

def evaluate_environment(db_path: str, task_id: str) -> float:
    """Dispatches to the correct grader."""
    if task_id == "easy":
        return grade_easy(db_path)
    elif task_id == "medium":
        return grade_medium(db_path)
    elif task_id == "hard":
        return grade_hard(db_path)
    return 0.0

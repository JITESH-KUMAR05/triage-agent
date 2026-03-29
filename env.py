from typing import Tuple, Dict, Any, Optional
import sqlite3
import json

from models import Action, Observation, Reward, ActionType, Category, EmailPreview

class EmailTriageEnv:
    def __init__(self, db_path: str = "emails.db"):
        self.db_path = db_path
        self.task_id = "easy"
        self.max_steps = 50
        self.current_step = 0
        self.stats = {"processed": 0, "errors": 0, "archived": 0}
        
    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def reset(self, task_id: str = "easy") -> Observation:
        """Resets the environment and returns the initial observation."""
        self.task_id = task_id
        self.current_step = 0
        self.stats = {"processed": 0, "errors": 0, "archived": 0}
        
        # We assume data_gen.py.seed_database has been called externally or we call it here
        from data_gen import seed_database
        seed_database(self.db_path, task_id, num_emails=20) # Small for testing, can increase later
        
        return self._get_observation()

    def _get_observation(self, feedback: str = None, selected_email_full: Dict = None) -> Observation:
        conn = self._get_conn()
        cursor = conn.cursor()
        
        # Get unarchived emails for inbox preview
        cursor.execute('''
            SELECT id, sender, subject, body, thread_id, current_category, is_read 
            FROM emails 
            WHERE is_archived = FALSE 
            LIMIT 10
        ''')
        rows = cursor.fetchall()
        
        previews = []
        for r in rows:
            labels = []
            if r["current_category"]:
                labels.append(r["current_category"])
            
            previews.append(EmailPreview(
                id=r["id"],
                sender=r["sender"],
                subject=r["subject"],
                preview=r["body"][:100] + "...",
                thread_id=r["thread_id"],
                labels=labels,
                is_read=bool(r["is_read"])
            ))

        # Get all drafts
        cursor.execute('SELECT id, draft_reply FROM emails WHERE draft_reply IS NOT NULL')
        drafts = {r["id"]: r["draft_reply"] for r in cursor.fetchall()}
        
        conn.close()

        selected_email_preview = None
        full_content = None
        
        if selected_email_full:
            labels = []
            if selected_email_full["current_category"]:
                labels.append(selected_email_full["current_category"])
                
            selected_email_preview = EmailPreview(
                id=selected_email_full["id"],
                sender=selected_email_full["sender"],
                subject=selected_email_full["subject"],
                preview=selected_email_full["body"][:100] + "...",
                thread_id=selected_email_full["thread_id"],
                labels=labels,
                is_read=True
            )
            full_content = selected_email_full["body"]

        return Observation(
            inbox_previews=previews,
            selected_email=selected_email_preview,
            full_content=full_content,
            drafts=drafts,
            task_id=self.task_id,
            stats=self.stats,
            feedback=feedback
        )

    def state(self) -> Dict[str, Any]:
        """Returns the full internal state (for debugging)."""
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM emails')
        emails = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return {
            "task_id": self.task_id,
            "step": self.current_step,
            "stats": self.stats,
            "emails": emails
        }

    def step(self, action: Action) -> Tuple[Observation, Reward, bool, Dict[str, Any]]:
        self.current_step += 1
        conn = self._get_conn()
        cursor = conn.cursor()
        
        reward_score = 0.0
        feedback = ""
        is_done = False
        selected_email_full = None
        
        if action.type == ActionType.NOOP:
            feedback = "Took no action."
            is_done = True
            
        elif action.type == ActionType.READ:
            if not action.email_id:
                feedback = "Error: email_id required for READ."
                self.stats["errors"] += 1
                reward_score -= 0.05
            else:
                cursor.execute('SELECT * FROM emails WHERE id = ?', (action.email_id,))
                row = cursor.fetchone()
                if row:
                    selected_email_full = dict(row)
                    cursor.execute('UPDATE emails SET is_read = TRUE WHERE id = ?', (action.email_id,))
                    conn.commit()
                    feedback = f"Reading email {action.email_id}"
                else:
                    feedback = f"Error: Email {action.email_id} not found."
                    self.stats["errors"] += 1
                    reward_score -= 0.05
                    
        elif action.type == ActionType.CLASSIFY:
            if not action.email_id or not action.text:
                feedback = "Error: email_id and text (category) required for CLASSIFY."
            else:
                cursor.execute('SELECT gold_category FROM emails WHERE id = ?', (action.email_id,))
                row = cursor.fetchone()
                if row:
                    gold = row["gold_category"]
                    cursor.execute('UPDATE emails SET current_category = ? WHERE id = ?', (action.text.lower(), action.email_id))
                    conn.commit()
                    self.stats["processed"] += 1
                    if action.text.lower() == gold:
                        reward_score += 0.2
                        feedback = f"Correctly classified {action.email_id} as {action.text}"
                    else:
                        reward_score -= 0.1
                        feedback = f"Classified {action.email_id} as {action.text}"
                else:
                    feedback = "Error: Email not found."
                    
        elif action.type == ActionType.ARCHIVE:
            if not action.email_id:
                feedback = "Error: email_id required."
            else:
                cursor.execute('UPDATE emails SET is_archived = TRUE WHERE id = ?', (action.email_id,))
                conn.commit()
                self.stats["archived"] += 1
                reward_score += 0.05 # small reward for cleaning inbox
                feedback = f"Archived {action.email_id}"

        elif action.type == ActionType.DRAFT_REPLY:
            if not action.email_id or not action.text:
                feedback = "Error: email_id and text required for DRAFT_REPLY."
            else:
                cursor.execute('UPDATE emails SET draft_reply = ? WHERE id = ?', (action.text, action.email_id))
                conn.commit()
                self.stats["processed"] += 1
                reward_score += 0.3
                feedback = f"Drafted reply for {action.email_id}"
                
        elif action.type == ActionType.FORWARD:
            if not action.email_id or not action.text:
                feedback = "Error: email_id and text (email address) required for FORWARD."
            else:
                cursor.execute('UPDATE emails SET forwarded_to = ?, is_archived = TRUE WHERE id = ?', (action.text, action.email_id))
                conn.commit()
                self.stats["archived"] += 1
                reward_score += 0.2
                feedback = f"Forwarded and archived {action.email_id}"
        
        conn.close()
        
        # Check termination
        if self.current_step >= self.max_steps:
            is_done = True
            
        # Post-episode grading will happen outside the step loop or at is_done
        # For now, we return shaped rewards.
        
        observation = self._get_observation(feedback=feedback, selected_email_full=selected_email_full)
        
        # If inbox is fully empty, episode is done
        if len(observation.inbox_previews) == 0:
            is_done = True
            
        reward = Reward(score=reward_score, is_done=is_done, info=feedback)
        info = {"current_step": self.current_step}
        
        return observation, reward, is_done, info


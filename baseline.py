import os
import json
import logging
from openai import AzureOpenAI
from pydantic import ValidationError
from dotenv import load_dotenv

load_dotenv()

from env import EmailTriageEnv
from models import Action, ActionType
from graders import evaluate_environment

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_azure_client() -> AzureOpenAI:
    """Initializes the Azure OpenAI Client from environment variables."""
    try:
        client = AzureOpenAI(
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"]
        )
        return client
    except KeyError as e:
        raise RuntimeError(f"Missing required Azure OpenAI environment variable: {e}")

def get_agent_action(client: AzureOpenAI, obs_json: str, system_prompt: str) -> Action:
    """Queries the LLM for the next action, enforcing JSON validation."""
    deployment_name = os.environ.get("AZUREOPENAI_DEPLOYMENT_NAME", "gpt-4o")
    
    response = client.chat.completions.create(
        model=deployment_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Current Observation:\n{obs_json}"}
        ],
        response_format={"type": "json_object"},
        temperature=0.1
    )
    
    raw_response = response.choices[0].message.content
    try:
        # Parse and validate against our Pydantic model
        action_dict = json.loads(raw_response)
        action = Action(**action_dict)
        return action
    except (ValidationError, json.JSONDecodeError) as e:
        logger.warning(f"Failed to parse action, returning NOOP. Error: {e}")
        return Action(type=ActionType.NOOP)

def run_baseline(task_id: str, max_steps: int = 50):
    logger.info(f"--- Starting Baseline Run for Task: {task_id} ---")
    
    env = EmailTriageEnv(db_path=f"emails_{task_id}.db")
    obs = env.reset(task_id=task_id)
    client = get_azure_client()
    
    system_prompt = '''You are an expert Email Triage AI Agent. 
    You manage an inbox. You must output exactly one JSON object representing your next action.
    The JSON structure must match this schema:
    {
      "type": "read" | "classify" | "draft_reply" | "forward" | "archive" | "noop",
      "email_id": "string id of the email (optional)",
      "text": "text for draft, forwarding address, or category label (urgent/spam/normal) (optional)"
    }
    
    CRITICAL INSTRUCTIONS:
    1. You MUST process the ENTIRE inbox before returning "noop". Do not return "noop" if there are unclassified or unarchived emails in the inbox.
    2. Workflow for EACH email:
       - READ the email (if it is not read yet).
       - CLASSIFY the email exactly as "urgent", "spam", or "normal".
       - DRAFT_REPLY if it requires a response.
       - ARCHIVE or FORWARD the email to remove it from the active inbox list.
    3. You can see the states of the emails (e.g. if you classified them) in your inbox_previews observation.
    4. Keep doing actions until `inbox_previews` is completely empty. Then you can return "noop".
    '''
    
    total_reward = 0.0
    for step in range(max_steps):
        obs_json = obs.model_dump_json(indent=2)
        # To avoid blowing up context, you might want to truncate long observations in a real setup
        
        action = get_agent_action(client, obs_json, system_prompt)
        logger.info(f"Step {step+1}: Agent decided {action.type} on {action.email_id}")
        
        obs, reward, done, info = env.step(action)
        total_reward += reward.score
        
        if done:
            logger.info(f"Episode done at step {step+1}. Reason: {reward.info}")
            break
            
    final_score = evaluate_environment(env.db_path, task_id)
    logger.info(f"Task: {task_id} | Final Task Score (0.0-1.0): {final_score:.2f} | Cumulative Step Reward: {total_reward:.2f}\n")
    return final_score

if __name__ == "__main__":
    # Ensure Azure vars exist before running
    required_vars = ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZUREOPENAI_DEPLOYMENT_NAME"]
    missing = [v for v in required_vars if v not in os.environ]
    
    if missing:
        print(f"ERROR: Missing environment variables: {', '.join(missing)}")
        print("Please run: uv run baseline.py after setting them.")
    else:
        # Test easy task baseline
        run_baseline("easy", max_steps=40)

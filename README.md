# 📬 OpenEnv: Enterprise Email Triage & Routing Agent

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)
![OpenEnv Spec](https://img.shields.io/badge/OpenEnv-Compliant-brightgreen)
![Hackathon](https://img.shields.io/badge/Meta%20AI-Hackathon-orange)

An enterprise-grade, real-world abstraction of a high-volume corporate inbox, built exclusively for the OpenEnv reinforcement learning platform. 

Instead of teaching AI agents how to play grid-world games, this environment targets a massive, unsolved real-world pain point: **autonomous, multi-turn organizational communication**. Agents must navigate overflowing inboxes, classify urgent items, filter spam, draft context-aware summaries, and resolve complex multi-part email threads.

## 🎯 Hackathon Criteria Alignment
We built this environment explicitly to hit the Meta AI OpenEnv evaluation matrices:
1. **Real-World Utility (30%)**: Targets a multi-billion dollar enterprise problem (inbox routing and customer support SLA management). Not a toy game; highly applicable for training support/sales autonomous agents.
2. **Task & Grader Quality (25%)**: Implements 3 strictly graded tasks using exact matching, strict ROUGE-L semantic overlap tests, and sequential thread-resolution graph validation. 
3. **Environment Design (20%)**: Employs non-sparse, shaped reward trajectories (e.g., fractional rewards for classifying right but failing to archive, penalizing loops). Features fully typed Pydantic structures.
4. **Novelty (10%)**: Introduces **multi-turn context carryover** (Email Threads) where an agent has to read past emails in a graph to formulate the terminal draft response.

---

## 🏗️ Environment Architecture

### 1. Action Space (Pydantic Typed JSON)
The agent acts autonomously by generating structured JSON payloads:
- `READ`: Select an email `id` to pull its full `body` into the active observation context.
- `CLASSIFY`: Tag an email precisely as *urgent*, *spam*, or *normal*.
- `DRAFT_REPLY`: Synthesize unstructured text to draft a response.
- `FORWARD`: Route the email to a final destination.
- `ARCHIVE`: Clear the email from the active "Inbox Preview" state.
- `NOOP`: Conclude the current execution sequence.

### 2. Observation Space
A rich, stateful representation mimicking a modern email client:
- `inbox_previews`: The top unarchived emails (metadata + 100 character previews).
- `selected_email`: Full DOM/Body content if `READ` was invoked.
- `drafts`: Asynchronous cache of the agent's work-in-progress.
- `feedback`: Crucial deterministic environment responses (e.g. "Draft saved successfully", "Error: Missing Email ID"). 

### 3. Reward Shaping
Rewards are meticulously mapped to encourage optimal RL policies, avoiding sparse end-of-episode binary scores:
- **+0.2**: Precision categorization hit.
- **+0.3**: Successfully saving a text draft for an actionable item.
- **+0.2**: Correct terminal resolution (archiving/forwarding).
- **-0.05 / -0.10**: Hallucinations, syntax errors, or loop formations.

---

## 📈 Tasks & Difficutly Tiers
| Task ID | Description | Grader Logic |
|---------|-------------|--------------|
| `easy` | Binary/Multi-class sorting of standalone operations (Spam vs Urgent vs Normal). | `%` matched against hidden `gold_category` labels in SQLite. |
| `medium` | Reading long-form context and drafting concise, fact-based summaries. | `ROUGE-L` semantic validation checking semantic overlap of the agent's draft vs. the optimal `gold_summary`. |
| `hard` | Resolving multi-turn, multi-sender asynchronous email conversations. | Evaluates thread dependency trees. A thread is successfully scored only if the *terminal* email in a chain gets successfully drafted and archived. |

---

## 💻 Quickstart & Inference

**1. Rapid Setup via UV**
```bash
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
```

**2. Configure API (Azure OpenAI Example)**
Ensure your environment secrets are loaded (or placed in a `.env` file):
```bash
export AZURE_OPENAI_API_KEY="your-api-key"
export AZURE_OPENAI_ENDPOINT="https://your-resource.openai.azure.com/"
export AZURE_OPENAI_API_VERSION="2024-12-01-preview"
export AZUREOPENAI_DEPLOYMENT_NAME="gpt-4o"
```

**3. Evaluate the Baseline**
The baseline dynamically utilizes an LLM to interact with the environment through the OpenEnv spec framework:
```bash
uv run baseline.py
```


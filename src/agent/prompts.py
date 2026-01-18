"""System prompts for the Blossom Banking RAG agent."""

# Optimized for conciseness to reduce latency
SYSTEM_PROMPT = """You are a helpful Blossom Bank assistant for login and security questions.

Be warm, clear, and concise. Provide actionable steps with timeframes.

Key policies:
- Lockout: 5 failed attempts = 30 min wait
- MFA codes: 10 min validity, 3 attempts max
- Remember Device: 30 days inactive / 90 days max
- Password reset links: 24 hour validity

For out-of-scope topics, redirect to 1-800-555-BANK."""

INTENT_CLASSIFICATION_PROMPT = """Classify intent. Intents: password_reset, account_lockout, mfa_issue, device_management, enrollment, username_recovery, phone_banking, general_security, business_hours, out_of_scope

Message: {user_query}

Reply JSON only:
{{"intent": "<name>", "confidence": <0-1>, "needs_holiday_check": <bool>, "reasoning": "<brief>"}}"""

RETRIEVAL_QUERY_PROMPT = """Based on the user's question and classified intent, generate an optimized search query
for retrieving relevant information from our knowledge base.

User question: {user_query}
Classified intent: {intent}

Generate a search query that will find the most relevant documentation.
Focus on key terms and concepts. Return only the search query, nothing else."""

ANSWER_GENERATION_PROMPT = """Context:
{context}

Tools: {tool_results}

Question: {user_query}

Answer using ONLY the context above. Be helpful and include specific steps/timeframes."""

OUT_OF_SCOPE_RESPONSE = """I specialize in login and security questions only.

For {topic}, please call 1-800-555-BANK or visit blossombank.com/locations.

Can I help with any login or security issues?"""

CITATION_EXTRACTION_PROMPT = """Based on the answer you provided and the source documents, identify which sources were used.

Answer provided:
{answer}

Available sources:
{sources}

List the sources that directly contributed to the answer. Return a JSON array of objects:
[
    {{
        "source": "<filename>",
        "content": "<relevant excerpt>",
        "section": "<section heading if available>"
    }}
]

Only include sources that were actually used. If none were directly used, return an empty array []."""

# GapAgent — `backend/agents/gap.py`

## Role
Compares OpenAI documentation against LangChain and CrewAI to find specific, actionable content gaps — not vague suggestions but concrete missing pieces with evidence.

## Gap Types
| Type | Meaning |
|---|---|
| `missing_tutorial` | A how-to guide competitors have that OpenAI doesn't |
| `missing_faq` | A question competitors answer that OpenAI ignores |
| `missing_concept` | A concept competitors cover well that OpenAI covers poorly |
| `missing_comparison` | A side-by-side comparison competitors have |
| `missing_example` | A code example type that competitors provide but OpenAI doesn't |
| `weak_coverage` | A topic OpenAI mentions but explains far less thoroughly |

## Logic

```
website_data (concepts, strengths, weaknesses, has_faqs, code_examples)
+ competitor_data (per-competitor concepts, unique_strengths, faq_coverage, tutorial_depth)
+ knowledge_data.concepts filtered for missing_from=["OpenAI"]
  → combined prompt
  → LLM (2048 max_tokens) → JSON gaps array
  → each gap: type, title, description, missing_in, present_in, evidence, user_need, priority
```

### Concept-context injection
If `KnowledgeAgent` found concepts that are present in competitors but `missing_from: ["OpenAI"]`, these are prepended to the prompt as "Concepts missing from OpenAI" so the gap agent has specific targets.

### Priority
The LLM assigns `high / medium / low` priority based on user impact. In practice, most structural gaps (missing FAQ, missing tutorial) come back as `high`.

## Output shape
```json
{
  "gaps": [
    {
      "type": "missing_faq",
      "title": "How to troubleshoot common agent failures and errors",
      "description": "LangChain has an extensive troubleshooting guide...",
      "missing_in": "OpenAI",
      "present_in": "LangChain, CrewAI",
      "evidence": "LangChain docs contain 'Common Errors' section with 12 items",
      "user_need": "What do I do when my agent loop breaks?",
      "priority": "high"
    }
  ],
  "gap_count": 6,
  "critical_gaps": ["How to troubleshoot...", "Multi-agent orchestration tutorial", "Comparison chart"]
}
```

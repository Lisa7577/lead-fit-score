# LLM or rules?

I tested three ways to use the free text on the 300 leads. In each case the text only picks one of 7 categories (concrete project, vague, support, and so on), and fixed points do the rest. The LLM never gives the score, so the score stays explainable.

| At the threshold of 60 | Won kept | AUC won / disqualified | Difficult messages understood |
|---|---|---|---|
| Rules, no free text (active) | 56 of 58 | 0.90 | not applicable |
| Rules and keywords | 57 of 58 | 0.92 | 4 of 26 |
| Rules and LLM (Gemini Flash-Lite) | 54 of 58 | 0.91 | 26 of 26 |

**Where the LLM adds value.** It understands other languages, new wording and traps. "We run a language school and need automated reminders" is a real project, but the keyword "school" marks it as a student. Of 8 real projects in the difficult set, keywords wrongly penalised 3.

**Where it does not**

- **On fields that are already structured.** Size, email type and job title need no interpretation. The number written in the text ("8k contacts") only repeats `contacts_in_account`: this was true in 116 cases out of 116.
- **On these 300 leads.** The messages follow only 16 patterns, and irrelevant ones mostly come from leads that email and job title already score low.
- **When the category is unclear.** The LLM read "Need help setting up our first campaigns" as a support request, yet 4 of the 32 leads who wrote it became customers. That one sentence explains the lost customers.
- **When the answer must be fast and certain.** Median response time was 1.8 s and the service was sometimes overloaded. The API allows it 1.2 s, then falls back to keywords.

**My choice.** Rules alone for now. I would add the LLM once real messages show enough variety, starting with other languages and long messages.

*Limit: Claude wrote both the 26 difficult messages and the category definitions. They show what an LLM can do, not how often it would matter.*

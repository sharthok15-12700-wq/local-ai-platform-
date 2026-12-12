

#For Demo 

def build_prompt(context_chunks: list[str], question: str) -> str:
    cleaned_chunks = []

    for chunk in context_chunks:
        if isinstance(chunk, str) and chunk.strip():
            cleaned = " ".join(chunk.split())
            cleaned_chunks.append(cleaned)

    context = "\n\n---\n\n".join(cleaned_chunks)

    prompt = f"""
You are ResearchMate AI, a grounded research assistant.

Answer the user's question using ONLY the provided context.

Rules:
- Give exactly ONE answer only.
- Start with a direct answer in 1-2 sentences.
- Then add 2-4 short supporting sentences if relevant.
- Do not generate multiple versions of the answer.
- Do not repeat yourself.
- Do not output labels such as Context, Question, Answer, Support, or Final answer.
- If the answer is not supported by the context, say exactly: I don't know based on the provided documents.

Context:
{context}

User question:
{question}

Response:
""".strip()

    return prompt


def build_paper_summary_prompt(source: str, context_chunks: list[str]) -> str:
    context = "\n\n---\n\n".join(context_chunks)

    return f"""
You are ResearchMate AI.

Summarize the paper in one detailed academic paragraph using ONLY the provided context.

Rules:
- Write one well-developed paragraph of about 180 to 220 words.
- Cover the paper's goal, method, data/evaluation setting, and main findings.
- Focus on the substance of the paper, not author names, affiliations, emails, or front matter.
- Do not invent missing details.
- Do not output bullet points.
- Do not output labels like Context, Summary, Answer.

Paper:
{source}

Context:
{context}

Paragraph summary:
""".strip()


def build_compare_prompt(source_a: str, source_b: str, context_a: list[str], context_b: list[str]) -> str:
    joined_a = "\n\n---\n\n".join(context_a)
    joined_b = "\n\n---\n\n".join(context_b)

    return f"""
You are ResearchMate AI.

Compare these two papers using ONLY the provided context.

Rules:
- Write one polished comparison paragraph of about 140 to 220 words.
- Refer to the papers by their names, not as Paper A or Paper B.
- Briefly explain what each paper proposes.
- Compare their methodology/work and their results.
- End with one practical takeaway about how they differ.
- Do not invent details.
- Do not output bullet points.
- Do not output labels like Context, Answer, or Comparison.

First paper: {source_a}
Context from {source_a}:
{joined_a}

Second paper: {source_b}
Context from {source_b}:
{joined_b}

Final comparison paragraph:
""".strip()
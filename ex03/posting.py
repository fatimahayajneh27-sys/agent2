import os
import re
import sys
import json
import urllib.request
import urllib.error


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"
TEMPERATURE = 0.5
MAX_TOKENS = 1000

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_OUTPUT_FILE = os.path.join(SCRIPT_DIR, "index.html")
HTML_JOBS_PLACEHOLDER = "<!-- JOB_POSTINGS -->"
JOBS_FILE = os.path.join(SCRIPT_DIR, "jobs.txt")
JOB_SEPARATOR = "---"

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Job Postings</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>

    <header class="site-header">
        <div class="header-inner">
            <p class="publication-label">Communications</p>
            <h1 class="publication-name">We're Hiring</h1>
            <p class="publication-tagline">Come build something worth building.</p>
        </div>
    </header>

    <main class="container">
        <div class="postings-list">
            <!-- JOB_POSTINGS -->
        </div>
    </main>

    <footer class="site-footer">
        <p>Agentic 2x0 &mdash; Two Minds, One Voice &mdash; Discovery Piscine AI</p>
    </footer>

</body>
</html>
"""


def load_env() -> None:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(script_dir)
    candidates = [
        os.path.join(script_dir, ".env"),
        os.path.join(parent_dir, ".env"),
    ]

    filepath = None
    for candidate in candidates:
        if os.path.exists(candidate):
            filepath = candidate
            break

    if filepath is None:
        print("\n  [ERROR] .env file not found.\n")
        sys.exit(1)

    with open(filepath, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                print(f"  [WARNING] .env line {line_number} is not valid. Skipping.")
                continue
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()


def get_api_key() -> str:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key or key == "your_key_here":
        print("\n  [ERROR] GROQ_API_KEY is missing or still set to the placeholder.\n")
        sys.exit(1)
    return key


def call_ai(system_prompt: str, user_prompt: str) -> str:
    api_key = get_api_key()

    payload = json.dumps({
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt.strip()},
            {"role": "user", "content": user_prompt.strip()},
        ],
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }).encode("utf-8")

    req = urllib.request.Request(
        GROQ_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "python-urllib/3",
        },
    )

    print("\n  Sending your prompt to the AI...")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        status = e.code
        body = e.read().decode("utf-8")
        print(f"\n  [ERROR] Unexpected API response (HTTP {status}).\n  Details: {body}\n")
        sys.exit(1)
    except OSError:
        print("\n  [ERROR] Could not connect to api.groq.com.\n")
        sys.exit(1)

    print("  Response received.\n")
    return content


def load_jobs(filepath: str = JOBS_FILE) -> list:
    if not os.path.exists(filepath):
        print(f"\n  [ERROR] '{filepath}' not found.\n")
        sys.exit(1)

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    raw_chunks = re.split(r"^---$", content, flags=re.MULTILINE)
    jobs = []
    for chunk in raw_chunks:
        clean_lines = [l for l in chunk.split("\n") if not l.strip().startswith("#")]
        clean = "\n".join(clean_lines).strip()
        if clean:
            jobs.append(clean)

    if not jobs:
        print(f"  [ERROR] No job briefs found in '{filepath}'.")
        sys.exit(1)

    return jobs


def format_card(label: str, posting_content: str, is_arabic: bool = False) -> str:
    lines = posting_content.split("\n")
    formatted_lines = "\n".join(
        f"            <p>{line.strip()}</p>" if line.strip() else "            <br>"
        for line in lines
    )
    dir_attr = ' dir="rtl" lang="ar"' if is_arabic else ' lang="en"'
    return (
        f'        <div class="posting"{dir_attr}>\n'
        f'            <div class="posting-number">{label}</div>\n'
        f'{formatted_lines}\n'
        f'        </div>'
    )


def generate_html(en_postings: list, ar_postings: list, html_file: str = HTML_OUTPUT_FILE) -> None:
    cards = []

    for i, content in enumerate(en_postings, start=1):
        cards.append(format_card(f"English — Position {i}", content, is_arabic=False))

    for i, content in enumerate(ar_postings, start=1):
        cards.append(format_card(f"العربية — الوظيفة {i}", content, is_arabic=True))

    all_postings = "\n\n".join(cards)
    html = HTML_TEMPLATE.replace(HTML_JOBS_PLACEHOLDER, all_postings)

    with open(html_file, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"  {len(en_postings) + len(ar_postings)} posting block(s) written to '{html_file}'.")
    print(f"  Open '{html_file}' in your browser to see the results.\n")


SYSTEM_PROMPT = """
You are writing a job posting that combines clear, scannable structure with engaging journalistic clarity.
When structural rules and writing style conflict, structural constraints, factual accuracy, and concise formatting always take priority.

Follow this exact structure in order:
1. Title: A compelling, clear role title that makes the position sound worth applying for.
2. Company Pitch: At most 2 sentences introducing the team/company and why the role matters in everyday or practical terms.
3. Requirements: A structured, scannable list separating required and nice-to-have items accurately based only on the given brief.
4. Closing: A single closing sentence giving the reader a clear reason to apply or act now.

Do not invent facts not present in the job brief. Keep formatting clean and easy to scan. Write plain text without Markdown symbols like ** or #.
"""

ARABIC_SYSTEM_PROMPT = SYSTEM_PROMPT + """

Write the entire job posting in natural, clear, engaging Modern Standard Arabic while preserving the exact same structure, facts, company voice, and hierarchy rules. Keep technical terms natural for Arabic tech and business readers, and avoid Markdown symbols like ** or #.
"""

STYLE_REFERENCE = """
Fatima is a journalist specializing in engineering and technology with a strong focus on smart systems, applied engineering, and emerging tech. She enjoys breaking down complex technical concepts into clear, engaging stories that show how engineering shapes everyday life. Through thorough research and practical context, she helps readers understand both the promise and the real-world trade-offs of modern innovation.
"""

USER_PROMPT_TEMPLATE = """
Here is the job brief to turn into a posting:

{job_brief}

Apply the structure, hierarchy, and style reference from your instructions.
Keep it concise, accurate to the brief, and engaging.
"""


if __name__ == "__main__":
    load_env()
    jobs = load_jobs()
    print(f"\n  Found {len(jobs)} job brief(s) in '{JOBS_FILE}'.")

    en_system_prompt = SYSTEM_PROMPT.strip() + "\n\nStyle reference:\n" + STYLE_REFERENCE.strip()
    ar_system_prompt = ARABIC_SYSTEM_PROMPT.strip() + "\n\nStyle reference:\n" + STYLE_REFERENCE.strip()

    en_results = []
    ar_results = []

    for idx, job in enumerate(jobs, start=1):
        print(f"  Processing job {idx}/{len(jobs)} (EN)...")
        user_prompt = USER_PROMPT_TEMPLATE.format(job_brief=job)
        en_results.append(call_ai(en_system_prompt, user_prompt))

        print(f"  Processing job {idx}/{len(jobs)} (AR)...")
        ar_results.append(call_ai(ar_system_prompt, user_prompt))

    generate_html(en_results, ar_results)

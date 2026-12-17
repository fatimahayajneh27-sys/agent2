import os
import re
import sys
import json
import urllib.request
import urllib.error


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"
TEMPERATURE = 0.5
MAX_TOKENS = 600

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


def generate_html(postings: list, html_file: str = HTML_OUTPUT_FILE) -> None:
    html_postings = []
    for i, posting_content in enumerate(postings, start=1):
        lines = posting_content.split("\n")
        formatted_lines = "\n".join(
            f"            <p>{line.strip()}</p>" if line.strip() else "            <br>"
            for line in lines
        )
        html_postings.append(
            f'        <div class="posting">\n'
            f'            <div class="posting-number">Position {i}</div>\n'
            f'{formatted_lines}\n'
            f'        </div>'
        )

    all_postings = "\n\n".join(html_postings)
    html = HTML_TEMPLATE.replace(HTML_JOBS_PLACEHOLDER, all_postings)

    with open(html_file, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"  {len(postings)} posting(s) written to '{html_file}'.")
    print(f"  Open '{html_file}' in your browser to see the results.\n")


SYSTEM_PROMPT = """
You are a communications specialist writing clear, engaging job postings that pass an ATS scan while remaining inviting to applicants.
When structural constraints and stylistic flair conflict, structural rules, factual accuracy, and conciseness always take priority.

Every posting must include:
- A compelling title that makes the role sound worth applying for
- A company pitch of 2 sentences maximum
- A structured, scannable requirements section (separating required and nice-to-have details based only on the brief)
- A closing sentence giving the reader a clear reason to act now

Do not invent facts not present in the brief. Keep the layout clean and scannable. Write plain text without Markdown symbols like ** or *.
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

    full_system_prompt = SYSTEM_PROMPT.strip() + "\n\nStyle reference:\n" + STYLE_REFERENCE.strip()

    print(f"  Processing job 1/{len(jobs)}...")
    user_prompt = USER_PROMPT_TEMPLATE.format(job_brief=jobs[0])
    result = call_ai(full_system_prompt, user_prompt)

    print()
    generate_html([result])

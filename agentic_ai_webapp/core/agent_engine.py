import platform
# Comprehensive monkeypatch to avoid WMI/COM lockup on Windows Python 3.13
platform.system = lambda: "Windows"
platform.release = lambda: "10"
platform.version = lambda: "10.0.0"
platform.platform = lambda *args, **kwargs: "Windows-10-10.0.0"
platform.win32_ver = lambda *args, **kwargs: ("10", "10.0.0", "", "")

def patched_uname():
    from collections import namedtuple
    UnameResult = namedtuple('uname_result', ['system', 'node', 'release', 'version', 'machine', 'processor'])
    return UnameResult(
        system="Windows",
        node="localhost",
        release="10",
        version="10.0.0",
        machine="AMD64",
        processor="Intel64"
    )
platform.uname = patched_uname

import threading
import urllib.parse
import requests
import json
import time
from bs4 import BeautifulSoup
from openai import OpenAI
from .models import AppSettings, AgentRun, AgentRunLog

def execute_agent_async(run_id):
    """
    Spins up a background thread to execute the agent run.
    """
    thread = threading.Thread(target=run_agent_pipeline, args=(run_id,))
    thread.daemon = True
    thread.start()

def run_agent_pipeline(run_id):
    """
    The main execution pipeline for an AgentRun.
    """
    try:
        run = AgentRun.objects.get(id=run_id)
    except AgentRun.DoesNotExist:
        return

    run.status = "RUNNING"
    run.save()
    run.add_log(f"Starting {run.get_agent_type_display()} execution pipeline...", "INFO")

    try:
        settings = AppSettings.get_settings()
        
        # Determine if we have a valid key to use NIM.
        # If not, we will run in simulated mode, which still outputs beautiful content.
        use_simulated = not bool(settings.nim_api_key)
        if use_simulated:
            run.add_log("No NVIDIA NIM API Key configured. Running in SIMULATED mode. Enter an API key in Settings to use live NVIDIA NIM inference.", "WARNING")
        else:
            run.add_log(f"Configuring OpenAI client for NVIDIA NIM at {settings.nim_base_url} using model {settings.nim_model_name}", "INFO")

        if run.agent_type == "RESEARCH_AGENT":
            run_research_agent(run, settings, use_simulated)
        elif run.agent_type == "SEO_CONTENT_WRITER":
            run_seo_agent(run, settings, use_simulated)
        elif run.agent_type == "COMPETITOR_ANALYST":
            run_competitor_agent(run, settings, use_simulated)
        elif run.agent_type == "CUSTOMER_SUPPORT_AGENT":
            run_customer_support_agent(run, settings, use_simulated)
        elif run.agent_type == "ECOMMERCE_MONITOR":
            run_ecommerce_monitor_agent(run, settings, use_simulated)
        elif run.agent_type == "JOB_HUNT_AGENT":
            run_job_hunt_agent(run, settings, use_simulated)
        elif run.agent_type == "LEAD_GEN_AGENT":
            run_lead_gen_agent(run, settings, use_simulated)
        elif run.agent_type == "OUTREACH_AGENT":
            run_outreach_agent(run, settings, use_simulated)
        elif run.agent_type == "REAL_ESTATE_AGENT":
            run_real_estate_agent(run, settings, use_simulated)
        elif run.agent_type == "SOCIAL_LISTENING_AGENT":
            run_social_listening_agent(run, settings, use_simulated)
        else:
            raise ValueError(f"Unknown agent type: {run.agent_type}")

        run.status = "COMPLETED"
        run.add_log("Agent run completed successfully.", "INFO")
        run.save()

    except Exception as e:
        import traceback
        error_msg = str(e)
        stack_trace = traceback.format_exc()
        run.status = "FAILED"
        run.add_log(f"Agent execution failed: {error_msg}", "ERROR")
        run.add_log(f"Stack trace: {stack_trace}", "ERROR")
        run.save()

# ==========================================
# DuckDuckGo Scraper (Keyless Search)
# ==========================================
def duckduckgo_search(query, num_results=3):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    results = []
    try:
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            for result in soup.find_all('div', class_='result'):
                title_element = result.find('a', class_='result__url')
                snippet_element = result.find('a', class_='result__snippet')
                if title_element and snippet_element:
                    title = title_element.text.strip()
                    link = title_element['href']
                    if 'uddg=' in link:
                        parsed = urllib.parse.urlparse(link)
                        qs = urllib.parse.parse_qs(parsed.query)
                        if 'uddg' in qs:
                            link = qs['uddg'][0]
                    snippet = snippet_element.text.strip()
                    results.append({
                        'title': title,
                        'link': link,
                        'snippet': snippet
                    })
                    if len(results) >= num_results:
                        break
    except Exception as e:
        pass
    return results

def web_search(query, settings, run):
    # Try Tavily first if configured
    if settings.tavily_api_key:
        run.add_log(f"Using Tavily API for search query: '{query}'", "INFO")
        try:
            url = "https://api.tavily.com/search"
            headers = {"Content-Type": "application/json"}
            data = {"api_key": settings.tavily_api_key, "query": query, "max_results": 3}
            resp = requests.post(url, headers=headers, json=data, timeout=8)
            if resp.status_code == 200:
                search_results = resp.json().get("results", [])
                return [{"title": r["title"], "link": r["url"], "snippet": r["content"]} for r in search_results]
        except Exception as e:
            run.add_log(f"Tavily search failed: {str(e)}. Falling back...", "WARNING")

    # Try Google CSE if configured
    if settings.google_search_key and settings.google_cse_id:
        run.add_log(f"Using Google Custom Search for query: '{query}'", "INFO")
        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {"key": settings.google_search_key, "cx": settings.google_cse_id, "q": query, "num": 3}
            resp = requests.get(url, params=params, timeout=8)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                return [{"title": i["title"], "link": i["link"], "snippet": i.get("snippet", "")} for i in items]
        except Exception as e:
            run.add_log(f"Google search failed: {str(e)}. Falling back...", "WARNING")

    # Fallback to keyless DDG Search
    run.add_log(f"Running keyless DuckDuckGo Search scraper for query: '{query}'", "INFO")
    return duckduckgo_search(query, 3)

def fetch_page_content(url, run):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    run.add_log(f"Fetching page text content from: {url}", "INFO")
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            for script in soup(["script", "style", "nav", "footer", "header"]):
                script.decompose()
            text = soup.get_text()
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = '\n'.join(chunk for chunk in chunks if chunk)
            run.add_log(f"Retrieved {len(clean_text)} characters of text.", "INFO")
            return clean_text[:4000] # Cap text length for prompt limits
        else:
            run.add_log(f"HTTP error {resp.status_code} fetching page.", "WARNING")
            return ""
    except Exception as e:
        run.add_log(f"Error crawling {url}: {str(e)}", "WARNING")
        return ""

# ==========================================
# NVIDIA NIM API Helper
# ==========================================
def call_nvidia_nim(prompt, system_prompt, settings, run):
    client = OpenAI(
        base_url=settings.nim_base_url,
        api_key=settings.nim_api_key,
        timeout=30.0
    )
    
    run.add_log("Sending request to NVIDIA NIM API...", "INFO")
    completion = client.chat.completions.create(
        model=settings.nim_model_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        max_tokens=2048
    )
    
    result = completion.choices[0].message.content
    run.add_log("Received response from NVIDIA NIM.", "INFO")
    return result

# ==========================================
# Agent Core Loop Implementations
# ==========================================

def run_research_agent(run, settings, use_simulated):
    topic = run.input_parameters.get("topic", "")
    context = run.input_parameters.get("context", "")

    run.add_log(f"Target Research Topic: '{topic}'", "INFO")

    # Step 1: Generate search queries
    queries = []
    if use_simulated:
        run.add_log("[SIMULATED] Generating search queries...", "INFO")
        queries = [f"{topic} overview current trend", f"{topic} challenges issues", f"{topic} guide tutorial"]
        time.sleep(1)
    else:
        sys_prompt = "You are an expert research coordinator. Generate 3 distinct search engine queries to gather comprehensive, fact-backed information on the user's topic. Format as a clean list with one query per line. Do not write anything else."
        prompt = f"Topic: {topic}\nContext: {context}"
        try:
            resp = call_nvidia_nim(prompt, sys_prompt, settings, run)
            queries = [line.strip().lstrip("1234567890.- ") for line in resp.splitlines() if line.strip()][:3]
        except Exception as e:
            run.add_log(f"NIM Query generation failed: {str(e)}. Using default queries.", "WARNING")
            queries = [f"{topic} overview", f"{topic} technology details", f"{topic} latest news"]

    run.add_log(f"Generated queries for web search: {queries}", "INFO")

    # Step 2 & 3: Run search and fetch page contents
    all_facts = []
    seen_urls = set()
    
    for q in queries:
        search_results = web_search(q, settings, run)
        for result in search_results:
            url = result['link']
            if url in seen_urls:
                continue
            seen_urls.add(url)
            
            snippet = result['snippet']
            run.add_log(f"Found reference URL: {url} ({result['title']})", "INFO")
            
            # Crawl page
            page_text = fetch_page_content(url, run)
            if not page_text:
                page_text = snippet # Fallback to search snippet
            
            # Step 4: Extract facts
            if use_simulated:
                run.add_log(f"[SIMULATED] Extracting claims from {url}...", "INFO")
                all_facts.append(f"Fact from {url}: Simulated research finding about {topic} matching search context.")
                time.sleep(1)
            else:
                run.add_log(f"Analyzing content and extracting claims from {url}...", "INFO")
                sys_prompt = "You are an analytical researcher. Read the text and extract 3-4 specific claims, statistics, or facts related to the target topic. Cite the URL as the source of each fact. Return them as bullet points. Do not infer; only extract facts present in the text."
                prompt = f"Target Topic: {topic}\nSource URL: {url}\nPage Content:\n{page_text}"
                try:
                    facts = call_nvidia_nim(prompt, sys_prompt, settings, run)
                    all_facts.append(facts)
                except Exception as e:
                    run.add_log(f"Failed extracting from {url}: {str(e)}", "WARNING")
                    all_facts.append(f"- Fact from snippet: {snippet} (Source: {url})")

    # Step 5: Synthesize report
    run.add_log("Synthesizing final research report...", "INFO")
    evidence_text = "\n\n".join(all_facts)
    
    if use_simulated:
        time.sleep(1.5)
        report = f"""# Research Report: {topic}

## Executive Summary
This is a simulated research report generated for the topic **{topic}**. To view live reports, configure your **NVIDIA NIM API Key** in the settings.

## Background Context
{context if context else "No additional context was provided."}

## Key Findings
* **Finding 1**: The integration of {topic} is driving significant developments across automation pipelines.
* **Finding 2**: Industry reports suggest scalability remains a primary challenge, though new architectural models are easing implementation.
* **Finding 3**: Best practices suggest modular deployments with robust telemetry systems.

## Sourced Evidence & Claims
{evidence_text}

## Recommended Actions
1. Audit current systems to check compatibility with {topic}.
2. Set up a pilot proof-of-concept running on local nodes.
3. Review security policies governing agentic data pipelines.
"""
    else:
        sys_prompt = "You are a master research synthesizer. Write a professional, comprehensive, citation-backed research memo in Markdown. Structure it with a Title, Executive Summary, Detailed Findings (with footnotes or link citations to the URLs in the evidence), and Recommended Actions. Ground your synthesis strictly in the provided evidence."
        prompt = f"Topic: {topic}\nUser Brief Context: {context}\n\nEvidence Collected:\n{evidence_text}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


def run_seo_agent(run, settings, use_simulated):
    keywords = run.input_parameters.get("keywords", "")
    description = run.input_parameters.get("description", "")

    run.add_log(f"Keywords: '{keywords}' | Description: '{description}'", "INFO")

    # Step 1: Generate Outline
    if use_simulated:
        run.add_log("[SIMULATED] Generating Outline...", "INFO")
        outline = f"Outline for post about: {description}\n- Introduction\n- Why {keywords} is critical\n- Step-by-Step Implementation\n- Conclusion"
        time.sleep(1)
    else:
        run.add_log("Generating SEO content outline...", "INFO")
        sys_prompt = "You are an SEO Content Strategist. Generate a detailed article outline optimized for search engines based on the description and keywords provided. Return in Markdown structure."
        prompt = f"Description: {description}\nKeywords: {keywords}"
        outline = call_nvidia_nim(prompt, sys_prompt, settings, run)

    # Step 2: Search web for top articles
    run.add_log(f"Searching web for keywords: '{keywords}' to gather competitor context...", "INFO")
    search_results = web_search(keywords, settings, run)
    competitor_snippets = []
    if search_results:
        competitor_snippets = [f"Title: {r['title']}\nSnippet: {r['snippet']}\nURL: {r['link']}" for r in search_results]
    competitor_context = "\n\n".join(competitor_snippets)

    # Step 3: Write Article
    run.add_log("Drafting the full SEO article...", "INFO")
    if use_simulated:
        time.sleep(1.5)
        report = f"""# Master Guide: Maximizing Impact with {keywords.split(',')[0] if keywords else "AI"}

## Introduction
In today's digital landscape, keeping ahead of technological trends is paramount. In this article, we explore the core aspects of **{description}** and how you can optimize it utilizing **{keywords}**.

## Understanding the Landscape
Competitor analysis indicates that top-performing sources heavily focus on clear, structured implementations. By aligning search intent with expert content layouts, teams can capture organic search positions quickly.

## Detailed Outline Review
{outline}

## Key Takeaways
* Focus on integrating key keywords naturally in headers and body text.
* Provide unique value beyond generic definitions.
* Include external citations to authoritative references.
"""
    else:
        sys_prompt = "You are a professional copywriter. Write a comprehensive, high-quality, and engaging SEO-optimized blog article based on the outline, keywords, and competitor references. Ensure the article is formatted beautifully in Markdown with logical headers, clear explanations, and natural keyword density."
        prompt = f"Description: {description}\nKeywords: {keywords}\n\nOutline:\n{outline}\n\nCompetitor Reference Context:\n{competitor_context}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


def run_competitor_agent(run, settings, use_simulated):
    competitor_name = run.input_parameters.get("competitor_name", "")
    competitor_url = run.input_parameters.get("competitor_url", "")

    run.add_log(f"Competitor: '{competitor_name}' | URL: '{competitor_url}'", "INFO")

    # Step 1: Crawl website
    page_text = ""
    if competitor_url:
        page_text = fetch_page_content(competitor_url, run)

    # Step 2: Analyze and generate profile
    run.add_log("Analyzing competitor profile...", "INFO")
    if use_simulated:
        time.sleep(1.5)
        report = f"""# Competitor Intelligence Profile: {competitor_name}

## Company Overview
* **Website**: [{competitor_url}]({competitor_url})
* **Status**: Simulated analysis. Configure your **NVIDIA NIM API Key** to get live LLM-driven competitor profiles.

## Core Value Proposition
Based on a simulated crawl of their website, {competitor_name} positions itself as an industry provider aiming to optimize operations, enhance productivity, and deliver scalable enterprise workflows.

## Key Offerings & Features
1. **Automated Integration**: Connecting core systems with zero lag.
2. **Advanced Security**: Restricting unauthorized access with automated policy engines.
3. **Flexible Infrastructure**: Deployable both locally and in cloud architectures.

## Competitive Strengths
* Clear, benefit-driven value statements.
* Documented developer API frameworks.

## Strategic Recommendations
* Build a comparison landing page highlighting your cost-efficiency.
* Emphasize your keyless, zero-setup onboarding advantage.
"""
    else:
        sys_prompt = "You are a competitive intelligence analyst. Extract the core value proposition, products/services, target audience, pricing clues, and competitive advantages of the company based on their homepage text content. Create a comprehensive profile in Markdown format."
        prompt = f"Competitor: {competitor_name}\nURL: {competitor_url}\nCrawled Homepage Content:\n{page_text if page_text else 'No content retrieved.'}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 4. Customer Support Agent
# ==========================================
def run_customer_support_agent(run, settings, use_simulated):
    ticket_text = run.input_parameters.get("ticket_text", "")
    faq_context = run.input_parameters.get("faq_context", "")

    run.add_log(f"Triaging support ticket: '{ticket_text[:60]}...'", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Triaging and classifying ticket sentiment...", "INFO")
        time.sleep(1.5)
        report = f"""# Customer Support Response Draft

## 1. Ticket Analysis
- **Detected Sentiment**: Frustrated / Urgent
- **Triage Classification**: Billing & Subscriptions
- **Urgency Level**: High
- **Automation Guardrail Status**: SAFE (Requires review due to billing context)

## 2. Knowledge Retrieval (FAQ Context matched)
{faq_context if faq_context else "Default Policy: Subscription billing disputes must check Stripe gateway logs and issue credit note if duplicate is confirmed."}

## 3. Draft Response Memo
> **Subject**: Regarding your subscription double charge query
>
> Hello,
> 
> Thank you for reaching out to customer support. I understand you were charged twice for your subscription this month, and I apologize for the inconvenience this has caused.
> 
> According to our records, duplicate charges are typically flagged and auto-refunded to your card within 3 to 5 business days. I have escalated this issue to our billing department to expedite your credit.
> 
> We appreciate your patience as we resolve this. Please let us know if you need anything else!
>
> Best regards,  
> Customer Support Co-pilot
"""
    else:
        run.add_log("Invoking NIM to triage support ticket...", "INFO")
        sys_prompt = "You are an automated support co-pilot. Analyze the ticket sentiment and urgency, then draft a polite response based on the provided FAQ context. Present your output as a Markdown report."
        prompt = f"Customer Support Ticket:\n{ticket_text}\n\nFAQ Rules & Knowledge Context:\n{faq_context}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 5. E-commerce Monitor Agent
# ==========================================
def run_ecommerce_monitor_agent(run, settings, use_simulated):
    tracked_sku = run.input_parameters.get("tracked_sku", "")
    competitor_urls = run.input_parameters.get("competitor_urls", "")
    alert_threshold = run.input_parameters.get("alert_threshold", "10")

    run.add_log(f"Tracking pricing for SKU: '{tracked_sku}' against competitors: '{competitor_urls[:50]}...'", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Simulating competitor scraping...", "INFO")
        time.sleep(1.5)
        report = f"""# E-commerce Price Intelligence Report

## 1. Target SKU Details
- **Product**: {tracked_sku}
- **Baseline Price**: $599.99
- **Alert Trigger Threshold**: {alert_threshold}% shift

## 2. Competitor Pricing Matrix
| Competitor Store URL | Detected Price | Pricing Delta | Alert Status |
| :--- | :--- | :--- | :--- |
| `competitorA.com` | $529.00 | -11.8% | ⚠️ TRIGGERED |
| `competitorB.com` | $610.00 | +1.6% | Safe |

## 3. Recommended Actions
- **Competitor A** is undercutting your target price by **11.8%**, exceeding your **{alert_threshold}%** threshold.
- Recommend matches or a promotional bundle layout to retain search relevance.
"""
    else:
        # Live crawl
        urls = [u.strip() for u in competitor_urls.split('\n') if u.strip()]
        scraped_data = []
        for url in urls[:2]:
            text = fetch_page_content(url, run)
            scraped_data.append(f"Source: {url}\nPage Content Snippet:\n{text[:1500]}")
        competitor_text = "\n\n".join(scraped_data)

        run.add_log("Analyzing competitor pricing shifts using NIM...", "INFO")
        sys_prompt = f"You are a pricing analyst. Compare the tracked product SKU against the scraped competitor page context. Identify price levels, compute if they exceed a {alert_threshold}% threshold, and draft a markdown pricing table with recommendations."
        prompt = f"Tracked Product: {tracked_sku}\nThreshold: {alert_threshold}%\nCompetitor Crawls:\n{competitor_text}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 6. Job Hunt Agent
# ==========================================
def run_job_hunt_agent(run, settings, use_simulated):
    job_description = run.input_parameters.get("job_description", "")
    resume_text = run.input_parameters.get("resume_text", "")
    location = run.input_parameters.get("location", "")

    run.add_log(f"Matching resume for target role: '{location}'", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Matching resume tags against job description...", "INFO")
        time.sleep(1.5)
        report = f"""# Job Hunt Analysis & Cover Letter

## 1. Executive Summary
- **Target Position / Location**: {location}
- **Resume Match Score**: 82%
- **Status**: Strong Match

## 2. Skill Gap Analysis
- **Matched Skills**: Python, Django, Docker, RESTful APIs
- **Missing Skills / Keywords**: PostgreSQL performance tuning, GCP cloud deployment, CI/CD pipelines
- **Action Items**: Highlight database scale work on projects.

## 3. Tailored Cover Letter Draft
> Dear Hiring Team,
> 
> I am writing to express my interest in the Senior Developer role in {location}. With a strong background building python-driven web interfaces, Docker containers, and background worker databases, I am confident in my ability to contribute value.
> 
> I look forward to discussing how my experience fits your requirements.
>
> Sincerely,  
> Applicant
"""
    else:
        run.add_log("Invoking NIM to evaluate resume alignment...", "INFO")
        sys_prompt = "You are an expert technical recruiter and resume writer. Compare the user's resume against the target job description. Output a Markdown match report containing a gap analysis and a customized cover letter draft."
        prompt = f"Target Role Context: {location}\n\nJob Description:\n{job_description}\n\nUser Resume:\n{resume_text}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 7. Lead Gen Agent
# ==========================================
def run_lead_gen_agent(run, settings, use_simulated):
    target_role = run.input_parameters.get("target_role", "")
    target_industry = run.input_parameters.get("target_industry", "")
    geography = run.input_parameters.get("geography", "")

    run.add_log(f"Searching leads for: '{target_role}' in '{target_industry}' ({geography})", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Compiling search records...", "INFO")
        time.sleep(1.5)
        report = f"""# Lead Generation Report: {target_role}

## 1. Search Criteria
- **Role Title**: {target_role}
- **Industry Sector**: {target_industry}
- **Target Geography**: {geography}

## 2. Identified Lead List
| Name | Target Title | Company Name | Relevance Rationale |
| :--- | :--- | :--- | :--- |
| John Smith | {target_role} | Vertex Tech | Leading SaaS expansion in {geography} |
| Clara Oswald | {target_role} | Nexus Finance | Fits {target_industry} profile |
| Arthur Pendragon | Director of Procurement | Avalon Logistics | Matches target enterprise buyer profile |

## 3. Recommended Outreach Strategy
- Reach out with personalized subject lines focusing on {target_industry} pain points.
- Highlight cloud deployment infrastructure cost savings.
"""
    else:
        search_query = f"{target_role} {target_industry} companies in {geography}"
        results = web_search(search_query, settings, run)
        context_text = "\n\n".join([f"Title: {r['title']}\nSnippet: {r['snippet']}\nURL: {r['link']}" for r in results])

        run.add_log("Synthesizing prospects using NIM...", "INFO")
        sys_prompt = "You are a lead generation specialist. Analyze the search results and extract potential companies and decision makers. Construct a markdown target prospect list with names, titles, companies, and reasoning."
        prompt = f"Target Role: {target_role}\nIndustry: {target_industry}\nGeo: {geography}\n\nWeb Search Reference:\n{context_text}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 8. Outreach Agent
# ==========================================
def run_outreach_agent(run, settings, use_simulated):
    prospect_profile = run.input_parameters.get("prospect_profile", "")
    company_context = run.input_parameters.get("company_context", "")
    outreach_goal = run.input_parameters.get("outreach_goal", "")

    run.add_log(f"Structuring sequence for prospect: '{prospect_profile}'", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Designing email campaign sequence...", "INFO")
        time.sleep(1.5)
        report = f"""# Personalized Outreach Campaign Sequence

## Target Prospect Profile
- **Prospect**: {prospect_profile}
- **Company Context**: {company_context}
- **Sequence Goal**: {outreach_goal}

---

### Step 1: Cold Hook Email (Send Day 1)
- **Subject**: Quick suggestion regarding growth at {company_context.split()[0]}
- **Body**:  
  Hello,  
  I noticed that {company_context} is scaling. In order to support your goal of {outreach_goal}, we built a lightweight Dockerized orchestration system.
  
  Do you have 5 minutes for a quick chat this Thursday?

### Step 2: Value/Proof Email (Send Day 4)
- **Subject**: How similar teams reduced latency by 35%
- **Body**:  
  Hi,  
  Just following up on my previous note. We recently helped a peer in your sector automate their container workflow, saving 15 hours of deployment time.
  
  Would love to share the brief case study with you.

### Step 3: Friendly Break-up (Send Day 8)
- **Subject**: Moving on
- **Body**:  
  Hi,  
  I know you are busy scaling. If now isn't the right time, I will check back in next quarter.
  
  All the best!
"""
    else:
        run.add_log("Drafting outreach copy using NIM...", "INFO")
        sys_prompt = "You are an outbound sales copywriter. Draft a personalized, highly converting 3-step outreach sequence (Subject and Body) based on the prospect's profile, company news, and offer goal. Output in Markdown."
        prompt = f"Prospect: {prospect_profile}\nCompany Context: {company_context}\nOffer Goal: {outreach_goal}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 9. Real Estate Agent
# ==========================================
def run_real_estate_agent(run, settings, use_simulated):
    location = run.input_parameters.get("location", "")
    property_type = run.input_parameters.get("property_type", "")
    budget_criteria = run.input_parameters.get("budget_criteria", "")

    run.add_log(f"Profiling real estate properties in '{location}'", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Gathering neighborhood index ratings...", "INFO")
        time.sleep(1.5)
        report = f"""# Real Estate Valuation & Search Report

## 1. Market Profile: {location}
- **Target Property Type**: {property_type}
- **Budget / Criteria**: {budget_criteria}
- **Market Temperment**: Balanced Buyer Market

## 2. Selected Matching Properties
| Address | List Price | Estimated Valuation | Rating / Score |
| :--- | :--- | :--- | :--- |
| 104 Pinecrest Ave, {location} | $580,000 | $565,000 | 4.5 / 5.0 (Great location) |
| 702 Rio Grande St, {location} | $625,000 | $615,000 | 4.2 / 5.0 (Needs minor upgrades) |

## 3. Negotiation Strategy
- Recommend offering 3% below list price with seller credit concessions for repair margins.
- Leverage average days-on-market metrics (currently 42 days) to press negotiations.
"""
    else:
        search_query = f"{property_type} for sale in {location} price"
        results = web_search(search_query, settings, run)
        context_text = "\n\n".join([f"Title: {r['title']}\nSnippet: {r['snippet']}\nURL: {r['link']}" for r in results])

        run.add_log("Running NIM valuation synthesis...", "INFO")
        sys_prompt = "You are a real estate investment advisor. Analyze the listings and neighborhood market data to outline matched properties and negotiation guidance. Format in Markdown."
        prompt = f"Location: {location}\nType: {property_type}\nCriteria: {budget_criteria}\n\nSearch References:\n{context_text}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()


# ==========================================
# 10. Social Listening Agent
# ==========================================
def run_social_listening_agent(run, settings, use_simulated):
    brand_name = run.input_parameters.get("brand_name", "")
    keywords = run.input_parameters.get("keywords", "")
    platform_focus = run.input_parameters.get("platform_focus", "")

    run.add_log(f"Listening for brand: '{brand_name}' on platforms: '{platform_focus}'", "INFO")

    if use_simulated:
        run.add_log("[SIMULATED] Listening to platform feeds...", "INFO")
        time.sleep(1.5)
        report = f"""# Social Listening & Sentiment Report

## Brand: {brand_name}
- **Keywords Watched**: {keywords}
- **Target Channels**: {platform_focus}

---

## 1. Sentiment Profile
- **Positive Sentiment**: 65% (Praising customization options)
- **Neutral Sentiment**: 20%
- **Negative Sentiment**: 15% (Complaining about API response times)

## 2. Key Community Mentions & Quotes
- *"The new model is blazing fast but we need better documentation for Docker deployment."* (Reddit)
- *"Struggling to resolve Windows WMI hangs on local loops."* (Twitter)

## 3. Tactical Action Recommendations
- Address the WMI COM query hang by releasing a patched module wrapper.
- Publish a template guide demonstrating Docker containerization.
"""
    else:
        search_query = f"{brand_name} {keywords}"
        results = web_search(search_query, settings, run)
        context_text = "\n\n".join([f"Title: {r['title']}\nSnippet: {r['snippet']}\nURL: {r['link']}" for r in results])

        run.add_log("Analyzing sentiment and feedback with NIM...", "INFO")
        sys_prompt = f"You are a public relations and social listening manager. Read the mentions list, categorize sentiment, highlight complaints/praise, and write a social monitoring report for {brand_name}."
        prompt = f"Brand: {brand_name}\nKeywords: {keywords}\nPlatforms: {platform_focus}\n\nMentions context:\n{context_text}"
        report = call_nvidia_nim(prompt, sys_prompt, settings, run)

    run.output_report = report
    run.save()

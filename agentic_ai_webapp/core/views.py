from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib import messages
from .models import AppSettings, AgentRun, AgentRunLog
from .agent_engine import execute_agent_async
import json

def dashboard(view):
    runs = AgentRun.objects.all().order_by("-created_at")
    total_runs = runs.count()
    completed_runs = runs.filter(status="COMPLETED").count()
    failed_runs = runs.filter(status="FAILED").count()
    running_runs = runs.filter(status__in=["PENDING", "RUNNING"]).count()
    
    settings = AppSettings.get_settings()
    nim_configured = bool(settings.nim_api_key)
    
    context = {
        "total_runs": total_runs,
        "completed_runs": completed_runs,
        "failed_runs": failed_runs,
        "running_runs": running_runs,
        "recent_runs": runs[:5],
        "nim_configured": nim_configured,
        "settings": settings,
        "active_tab": "dashboard",
    }
    return render(view, "core/dashboard.html", context)

def settings_view(request):
    settings = AppSettings.get_settings()
    
    if request.method == "POST":
        settings.nim_api_key = request.POST.get("nim_api_key", "").strip()
        settings.nim_base_url = request.POST.get("nim_base_url", "https://integrate.api.nvidia.com/v1").strip()
        settings.nim_model_name = request.POST.get("nim_model_name", "meta/llama-3.1-8b-instruct").strip()
        settings.tavily_api_key = request.POST.get("tavily_api_key", "").strip()
        settings.google_search_key = request.POST.get("google_search_key", "").strip()
        settings.google_cse_id = request.POST.get("google_cse_id", "").strip()
        settings.save()
        messages.success(request, "API Configurations updated successfully.")
        return redirect("settings")

    context = {
        "settings": settings,
        "active_tab": "settings",
    }
    return render(request, "core/settings.html", context)

def run_agent_view(request):
    if request.method == "POST":
        agent_type = request.POST.get("agent_type")
        title = ""
        input_params = {}
        
        if agent_type == "RESEARCH_AGENT":
            topic = request.POST.get("research_topic", "").strip()
            context_brief = request.POST.get("research_context", "").strip()
            title = f"Research: {topic[:40]}"
            input_params = {"topic": topic, "context": context_brief}
        elif agent_type == "SEO_CONTENT_WRITER":
            keywords = request.POST.get("seo_keywords", "").strip()
            description = request.POST.get("seo_description", "").strip()
            title = f"SEO: {description[:40]}"
            input_params = {"keywords": keywords, "description": description}
        elif agent_type == "COMPETITOR_ANALYST":
            comp_name = request.POST.get("competitor_name", "").strip()
            comp_url = request.POST.get("competitor_url", "").strip()
            title = f"Analysis: {comp_name[:40]}"
            input_params = {"competitor_name": comp_name, "competitor_url": comp_url}
        elif agent_type == "CUSTOMER_SUPPORT_AGENT":
            ticket = request.POST.get("support_ticket", "").strip()
            faq = request.POST.get("support_faq", "").strip()
            title = f"Support: {ticket[:40]}"
            input_params = {"ticket_text": ticket, "faq_context": faq}
        elif agent_type == "ECOMMERCE_MONITOR":
            sku = request.POST.get("ecom_sku", "").strip()
            comp = request.POST.get("ecom_competitors", "").strip()
            thresh = request.POST.get("ecom_threshold", "10").strip()
            title = f"Monitor: {sku[:40]}"
            input_params = {"tracked_sku": sku, "competitor_urls": comp, "alert_threshold": thresh}
        elif agent_type == "JOB_HUNT_AGENT":
            jd = request.POST.get("job_description", "").strip()
            resume = request.POST.get("resume_text", "").strip()
            loc = request.POST.get("job_location", "").strip()
            title = f"Job Hunt: {loc[:40]}"
            input_params = {"job_description": jd, "resume_text": resume, "location": loc}
        elif agent_type == "LEAD_GEN_AGENT":
            role = request.POST.get("lead_role", "").strip()
            ind = request.POST.get("lead_industry", "").strip()
            geo = request.POST.get("lead_geography", "").strip()
            title = f"Lead Gen: {role[:40]} ({geo})"
            input_params = {"target_role": role, "target_industry": ind, "geography": geo}
        elif agent_type == "OUTREACH_AGENT":
            prospect = request.POST.get("outreach_prospect", "").strip()
            company = request.POST.get("outreach_company", "").strip()
            goal = request.POST.get("outreach_goal", "").strip()
            title = f"Outreach: {prospect[:40]} ({company})"
            input_params = {"prospect_profile": prospect, "company_context": company, "outreach_goal": goal}
        elif agent_type == "REAL_ESTATE_AGENT":
            loc = request.POST.get("prop_location", "").strip()
            ptype = request.POST.get("prop_type", "").strip()
            criteria = request.POST.get("prop_criteria", "").strip()
            title = f"Estate: {loc[:40]} ({ptype})"
            input_params = {"location": loc, "property_type": ptype, "budget_criteria": criteria}
        elif agent_type == "SOCIAL_LISTENING_AGENT":
            brand = request.POST.get("listen_brand", "").strip()
            keywords = request.POST.get("listen_keywords", "").strip()
            platform = request.POST.get("listen_platform", "").strip()
            title = f"Listening: {brand[:40]}"
            input_params = {"brand_name": brand, "keywords": keywords, "platform_focus": platform}

        if not title:
            messages.error(request, "Invalid agent submission parameters.")
            return redirect("run_agent")

        run = AgentRun.objects.create(
            agent_type=agent_type,
            title=title,
            input_parameters=input_params,
            status="PENDING"
        )
        
        # Trigger background execution
        execute_agent_async(run.id)
        
        return redirect("run_detail", run_id=run.id)

    context = {
        "active_tab": "run_agent",
    }
    return render(request, "core/run_agent.html", context)

def run_detail_view(request, run_id):
    run = get_object_or_404(AgentRun, id=run_id)
    context = {
        "run": run,
        "input_params_pretty": json.dumps(run.input_parameters, indent=2),
        "active_tab": "past_runs",
    }
    return render(request, "core/run_detail.html", context)

def run_logs_api(request, run_id):
    run = get_object_or_404(AgentRun, id=run_id)
    logs = run.logs.all().order_by("timestamp")
    logs_data = [
        {
            "timestamp": log.timestamp.strftime("%H:%M:%S"),
            "level": log.level,
            "message": log.message
        }
        for log in logs
    ]
    return JsonResponse({
        "status": run.status,
        "logs": logs_data,
        "output_report": run.output_report
    })

def past_runs_view(request):
    runs = AgentRun.objects.all().order_by("-created_at")
    context = {
        "runs": runs,
        "active_tab": "past_runs",
    }
    return render(request, "core/past_runs.html", context)

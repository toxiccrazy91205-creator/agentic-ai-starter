from django.db import models
import json

class AppSettings(models.Model):
    nim_api_key = models.CharField(max_length=255, blank=True, default="")
    nim_base_url = models.CharField(max_length=255, default="https://integrate.api.nvidia.com/v1")
    nim_model_name = models.CharField(max_length=255, default="meta/llama-3.1-8b-instruct")
    tavily_api_key = models.CharField(max_length=255, blank=True, default="")
    google_search_key = models.CharField(max_length=255, blank=True, default="")
    google_cse_id = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "App Settings"
        verbose_name_plural = "App Settings"

    def __str__(self):
        return f"Settings (Model: {self.nim_model_name})"

    @classmethod
    def get_settings(cls):
        obj, created = cls.objects.get_or_create(id=1)
        return obj


class AgentRun(models.Model):
    AGENT_CHOICES = [
        ("RESEARCH_AGENT", "Research Agent"),
        ("SEO_CONTENT_WRITER", "SEO Content Writer"),
        ("COMPETITOR_ANALYST", "Competitor Analyst"),
        ("CUSTOMER_SUPPORT_AGENT", "Customer Support Agent"),
        ("ECOMMERCE_MONITOR", "Ecommerce Monitor Agent"),
        ("JOB_HUNT_AGENT", "Job Hunt Agent"),
        ("LEAD_GEN_AGENT", "Lead Gen Agent"),
        ("OUTREACH_AGENT", "Outreach Agent"),
        ("REAL_ESTATE_AGENT", "Real Estate Agent"),
        ("SOCIAL_LISTENING_AGENT", "Social Listening Agent"),
    ]

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("RUNNING", "Running"),
        ("COMPLETED", "Completed"),
        ("FAILED", "Failed"),
    ]

    agent_type = models.CharField(max_length=50, choices=AGENT_CHOICES)
    title = models.CharField(max_length=255)
    input_parameters = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    output_report = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_agent_type_display()} - {self.title} ({self.status})"

    def add_log(self, message, level="INFO"):
        AgentRunLog.objects.create(run=self, message=message, level=level)


class AgentRunLog(models.Model):
    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="logs")
    timestamp = models.DateTimeField(auto_now_add=True)
    level = models.CharField(max_length=20, default="INFO")
    message = models.TextField()

    class Meta:
        ordering = ["timestamp"]

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.level}: {self.message[:50]}"

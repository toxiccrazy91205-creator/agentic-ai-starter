from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('settings/', views.settings_view, name='settings'),
    path('run/', views.run_agent_view, name='run_agent'),
    path('run/<int:run_id>/', views.run_detail_view, name='run_detail'),
    path('run/<int:run_id>/logs/', views.run_logs_api, name='run_logs_api'),
    path('past-runs/', views.past_runs_view, name='past_runs'),
]

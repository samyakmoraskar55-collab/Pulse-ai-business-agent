from django.contrib import admin
from .models import BusinessMetric, Incident, AgentAction, SimulationResult, OutcomeLearning


@admin.register(BusinessMetric)
class BusinessMetricAdmin(admin.ModelAdmin):
    list_display = ['metric_type', 'value', 'timestamp']
    list_filter = ['metric_type']


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ['title', 'incident_type', 'severity', 'status', 'revenue_at_risk', 'detected_at']
    list_filter = ['severity', 'status', 'incident_type', 'is_demo']
    search_fields = ['title', 'description']


@admin.register(AgentAction)
class AgentActionAdmin(admin.ModelAdmin):
    list_display = ['action_type', 'incident', 'status', 'risk_level', 'expected_recovery']
    list_filter = ['action_type', 'status', 'risk_level']


@admin.register(SimulationResult)
class SimulationResultAdmin(admin.ModelAdmin):
    list_display = ['action_label', 'incident', 'recovery_percentage', 'risk_score', 'is_recommended']


@admin.register(OutcomeLearning)
class OutcomeLearningAdmin(admin.ModelAdmin):
    list_display = ['incident', 'action_type', 'predicted_recovery_pct', 'actual_recovery_pct', 'was_successful', 'accuracy_score']
    list_filter = ['was_successful', 'action_type', 'incident_type']

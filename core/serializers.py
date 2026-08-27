from rest_framework import serializers
from .models import BusinessMetric, Incident, AgentAction, SimulationResult, OutcomeLearning


class BusinessMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessMetric
        fields = '__all__'


class AgentActionSerializer(serializers.ModelSerializer):
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    risk_level_display = serializers.CharField(source='get_risk_level_display', read_only=True)

    class Meta:
        model = AgentAction
        fields = '__all__'


class SimulationResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationResult
        fields = '__all__'


class OutcomeLearningSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutcomeLearning
        fields = '__all__'


class IncidentListSerializer(serializers.ModelSerializer):
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    incident_type_display = serializers.CharField(source='get_incident_type_display', read_only=True)

    class Meta:
        model = Incident
        fields = [
            'id', 'title', 'incident_type', 'incident_type_display',
            'severity', 'severity_display', 'status', 'status_display',
            'revenue_at_risk', 'recovered_revenue', 'anomaly_score',
            'detected_at', 'resolved_at', 'is_demo', 'demo_scenario',
        ]


class IncidentDetailSerializer(serializers.ModelSerializer):
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    incident_type_display = serializers.CharField(source='get_incident_type_display', read_only=True)
    actions = AgentActionSerializer(many=True, read_only=True)
    simulations = SimulationResultSerializer(many=True, read_only=True)
    outcomes = OutcomeLearningSerializer(many=True, read_only=True)
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Incident
        fields = '__all__'

    def get_timeline(self, obj):
        return obj.get_timeline()

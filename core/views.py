"""
Core API views for Pulse AI Business Operations Agent.
All endpoints are REST API returning JSON.
"""
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, Count, Q, Avg
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import BusinessMetric, Incident, AgentAction, SimulationResult, OutcomeLearning
from .serializers import (
    IncidentListSerializer, IncidentDetailSerializer,
    AgentActionSerializer, SimulationResultSerializer, OutcomeLearningSerializer
)
from .services.agent_orchestrator import AgentOrchestrator
from .services.learning_engine import LearningEngine
from .services.verification_engine import VerificationEngine


orchestrator = AgentOrchestrator()
learner = LearningEngine()
verifier = VerificationEngine()


# ─── DASHBOARD ───────────────────────────────────────────────────────────────

@api_view(['GET'])
def dashboard(request):
    """Return dashboard summary metrics"""
    incidents = Incident.objects.all()

    # Key metrics
    active_incidents = incidents.filter(
        status__in=['detected', 'investigating', 'simulating', 'deciding', 'awaiting_approval', 'acting', 'verifying']
    )
    resolved_incidents = incidents.filter(status__in=['resolved', 'closed'])

    revenue_at_risk = active_incidents.aggregate(total=Sum('revenue_at_risk'))['total'] or Decimal('0')
    recovered_revenue = incidents.aggregate(total=Sum('recovered_revenue'))['total'] or Decimal('0')

    # Agent success rate
    outcomes = OutcomeLearning.objects.all()
    total_outcomes = outcomes.count()
    successful_outcomes = outcomes.filter(was_successful=True).count()
    agent_success_rate = round((successful_outcomes / total_outcomes * 100) if total_outcomes > 0 else 0, 1)

    # Health score
    health = verifier.compute_health_score(incidents)

    # Recent incidents (last 10)
    recent = active_incidents.order_by('-detected_at')[:10]

    # Severity breakdown
    severity_breakdown = {
        'critical': active_incidents.filter(severity='critical').count(),
        'high': active_incidents.filter(severity='high').count(),
        'medium': active_incidents.filter(severity='medium').count(),
        'low': active_incidents.filter(severity='low').count(),
    }

    # Metrics trend (last 24 data points of payment success rate)
    payment_metrics = list(
        BusinessMetric.objects.filter(metric_type='payment_success_rate')
        .order_by('-timestamp')[:24]
        .values('value', 'timestamp')
    )
    payment_metrics.reverse()

    return Response({
        'revenue_at_risk': float(revenue_at_risk),
        'recovered_revenue': float(recovered_revenue),
        'active_incidents': active_incidents.count(),
        'total_incidents': incidents.count(),
        'resolved_incidents': resolved_incidents.count(),
        'agent_success_rate': agent_success_rate,
        'total_outcomes': total_outcomes,
        'health_score': health['overall_score'],
        'health_status': health['status'],
        'severity_breakdown': severity_breakdown,
        'recent_incidents': IncidentListSerializer(recent, many=True).data,
        'payment_trend': payment_metrics,
    })


# ─── INCIDENTS ───────────────────────────────────────────────────────────────

@api_view(['GET'])
def incident_list(request):
    """List incidents with optional filtering"""
    incidents = Incident.objects.all()

    # Filters
    status_filter = request.GET.get('status')
    severity_filter = request.GET.get('severity')
    type_filter = request.GET.get('type')
    is_demo = request.GET.get('demo')

    if status_filter:
        incidents = incidents.filter(status=status_filter)
    if severity_filter:
        incidents = incidents.filter(severity=severity_filter)
    if type_filter:
        incidents = incidents.filter(incident_type=type_filter)
    if is_demo is not None:
        incidents = incidents.filter(is_demo=(is_demo.lower() == 'true'))

    return Response(IncidentListSerializer(incidents, many=True).data)


@api_view(['GET'])
def incident_detail(request, pk):
    """Get full incident detail with actions, simulations, outcomes, and timeline"""
    try:
        incident = Incident.objects.get(pk=pk)
    except Incident.DoesNotExist:
        return Response({'error': 'Incident not found'}, status=404)

    return Response(IncidentDetailSerializer(incident).data)


@api_view(['POST'])
def investigate_incident(request, pk):
    """Trigger AI investigation for an incident"""
    try:
        incident = Incident.objects.get(pk=pk)
    except Incident.DoesNotExist:
        return Response({'error': 'Incident not found'}, status=404)

    if incident.status not in ['detected', 'investigating']:
        return Response({
            'error': f'Cannot investigate incident in status: {incident.status}',
            'current_status': incident.status
        }, status=400)

    try:
        result = orchestrator.investigate(incident)
        sim_results = orchestrator.simulate_actions(incident)
        action = orchestrator.decide_action(incident)

        return Response({
            'success': True,
            'root_cause': incident.root_cause,
            'ai_recommendation': incident.ai_recommendation,
            'status': incident.status,
            'using_llm': result.get('using_llm', False),
            'confidence': result.get('confidence', 0.8),
            'simulations': SimulationResultSerializer(sim_results, many=True).data,
            'action': AgentActionSerializer(action).data,
        })
    except Exception as e:
        return Response({'error': str(e)}, status=500)


@api_view(['GET'])
def simulate_incident(request, pk):
    """Get or re-run simulation for an incident"""
    try:
        incident = Incident.objects.get(pk=pk)
    except Incident.DoesNotExist:
        return Response({'error': 'Incident not found'}, status=404)

    # Return existing simulations or run new ones
    if not incident.simulations.exists():
        sim_results = orchestrator.simulate_actions(incident)
    else:
        sim_results = incident.simulations.all()

    return Response({
        'incident_id': incident.id,
        'revenue_at_risk': float(incident.revenue_at_risk),
        'simulations': SimulationResultSerializer(sim_results, many=True).data,
    })


@api_view(['POST'])
def approve_action(request, pk):
    """Approve or reject a pending action"""
    try:
        incident = Incident.objects.get(pk=pk)
    except Incident.DoesNotExist:
        return Response({'error': 'Incident not found'}, status=404)

    action_id = request.data.get('action_id')
    decision = request.data.get('decision', 'approve')  # 'approve' or 'reject'
    approved_by = request.data.get('approved_by', 'human_operator')

    try:
        action = incident.actions.get(pk=action_id)
    except AgentAction.DoesNotExist:
        # Find the most recent awaiting action
        action = incident.actions.filter(status='awaiting_approval').first()
        if not action:
            action = incident.actions.filter(status='recommended').first()
        if not action:
            return Response({'error': 'No pending action found'}, status=404)

    if decision == 'approve':
        action.status = 'approved'
        action.approved_by = approved_by
        action.save(update_fields=['status', 'approved_by'])
        incident.status = 'acting'
        incident.save(update_fields=['status'])
        return Response({
            'success': True,
            'message': f'Action approved. Ready to execute.',
            'action': AgentActionSerializer(action).data,
        })
    else:
        action.status = 'rejected'
        action.save(update_fields=['status'])
        incident.status = 'deciding'
        incident.save(update_fields=['status'])
        return Response({
            'success': True,
            'message': 'Action rejected. Incident returned to deciding stage.',
            'action': AgentActionSerializer(action).data,
        })


@api_view(['POST'])
def execute_action(request, pk):
    """Execute an approved action"""
    try:
        incident = Incident.objects.get(pk=pk)
    except Incident.DoesNotExist:
        return Response({'error': 'Incident not found'}, status=404)

    # Find approved action
    action = incident.actions.filter(status__in=['approved', 'recommended']).first()
    if not action:
        # Auto-approve low-risk actions that are still recommended
        action = incident.actions.filter(status='recommended', risk_level='low').first()
        if action:
            action.status = 'approved'
            action.save(update_fields=['status'])

    if not action:
        return Response({'error': 'No approved action found to execute'}, status=400)

    try:
        result = orchestrator.execute_action(action)
        return Response({
            'success': True,
            'result': result,
            'recovered_amount': result.get('recovered_amount', 0),
            'action': AgentActionSerializer(action).data,
            'incident_status': incident.status,
        })
    except Exception as e:
        return Response({'error': str(e)}, status=500)


@api_view(['POST'])
def verify_outcome(request, pk):
    """Verify the outcome of an executed action"""
    try:
        incident = Incident.objects.get(pk=pk)
    except Incident.DoesNotExist:
        return Response({'error': 'Incident not found'}, status=404)

    action = incident.actions.filter(status__in=['executed', 'completed']).first()
    if not action:
        return Response({'error': 'No executed action to verify'}, status=400)

    try:
        verification = orchestrator.verify_outcome(incident, action)
        outcome = orchestrator.store_learning(incident, action, verification)

        return Response({
            'success': True,
            'verification': verification,
            'insight': outcome.insight,
            'incident_status': incident.status,
            'outcome': OutcomeLearningSerializer(outcome).data,
        })
    except Exception as e:
        return Response({'error': str(e)}, status=500)


# ─── LEARNING ────────────────────────────────────────────────────────────────

@api_view(['GET'])
def learning_insights(request):
    """Get learning insights and historical performance"""
    insights = learner.get_learning_insights()
    recent_outcomes = OutcomeLearning.objects.select_related('incident', 'action').order_by('-created_at')[:20]

    return Response({
        **insights,
        'recent_outcomes': OutcomeLearningSerializer(recent_outcomes, many=True).data,
    })


# ─── DEMO MODE ───────────────────────────────────────────────────────────────

@api_view(['POST'])
def run_demo_scenario(request):
    """
    Trigger a demo scenario with pre-built synthetic data.
    Creates an incident with realistic evidence and runs partial workflow.
    """
    scenario = request.data.get('scenario')
    valid_scenarios = ['payment_failure_spike', 'checkout_abandonment', 'overdue_invoices']

    if scenario not in valid_scenarios:
        return Response({
            'error': f'Invalid scenario. Choose from: {valid_scenarios}'
        }, status=400)

    try:
        incident = _create_demo_incident(scenario)
        result = orchestrator.investigate(incident)
        sim_results = orchestrator.simulate_actions(incident)
        action = orchestrator.decide_action(incident)

        return Response({
            'success': True,
            'incident': IncidentDetailSerializer(incident).data,
            'using_llm': result.get('using_llm', False),
            'message': f'Demo scenario "{scenario}" created successfully. Navigate to the incident to continue the workflow.',
        })
    except Exception as e:
        import traceback
        return Response({'error': str(e), 'traceback': traceback.format_exc()}, status=500)


@api_view(['GET'])
def demo_scenarios(request):
    """Return available demo scenarios"""
    return Response({
        'scenarios': [
            {
                'id': 'payment_failure_spike',
                'title': 'Payment Failure Spike',
                'description': 'Payment gateway failures affecting 40% of transactions, putting ₹22,500 at risk',
                'severity': 'critical',
                'revenue_at_risk': 22500,
                'icon': '💳',
                'tags': ['Payments', 'Gateway', 'High Priority'],
            },
            {
                'id': 'checkout_abandonment',
                'title': 'Checkout Abandonment Surge',
                'description': 'Cart abandonment rate jumped to 68%, ₹23,400 in recoverable revenue',
                'severity': 'high',
                'revenue_at_risk': 23400,
                'icon': '🛒',
                'tags': ['Checkout', 'UX', 'Revenue'],
            },
            {
                'id': 'overdue_invoices',
                'title': 'Overdue B2B Invoices',
                'description': '₹85,000 in overdue invoices across 23 enterprise accounts',
                'severity': 'high',
                'revenue_at_risk': 85000,
                'icon': '📄',
                'tags': ['B2B', 'Collections', 'Enterprise'],
            },
        ]
    })


def _create_demo_incident(scenario: str) -> 'Incident':
    """Create a demo incident with pre-configured evidence"""
    configs = {
        'payment_failure_spike': {
            'title': 'Critical Payment Failure Spike – Gateway Timeout',
            'incident_type': 'payment_failure_spike',
            'severity': 'critical',
            'revenue_at_risk': Decimal('22500.00'),
            'anomaly_score': 4.2,
            'description': 'Payment failure rate has spiked from 4% baseline to 41%, affecting hundreds of transactions over the last 2 hours.',
            'evidence': {
                'failure_rate': 0.41,
                'baseline_rate': 0.04,
                'failed_transactions': 183,
                'affected_transactions': 247,
                'daily_transaction_volume': 500,
                'avg_transaction_value': 150,
                'affected_customers': 183,
                'z_score': 4.2,
                'detection_method': 'z_score',
                'gateway': 'primary_gateway',
                'error_codes': {'timeout': 72, 'declined': 45, 'network_error': 66},
                'peak_failure_hour': '14:00-15:00 UTC',
                'mobile_affected': True,
                'hours_ago': 2,
            },
        },
        'checkout_abandonment': {
            'title': 'Checkout Abandonment Surge – Mobile UX Issue',
            'incident_type': 'checkout_abandonment',
            'severity': 'high',
            'revenue_at_risk': Decimal('23400.00'),
            'anomaly_score': 3.1,
            'description': 'Checkout abandonment rate increased to 68% (baseline: 41%), concentrated on mobile users at the payment step.',
            'evidence': {
                'abandonment_rate': 0.68,
                'baseline_rate': 0.41,
                'daily_checkouts': 300,
                'abandoned_carts': 204,
                'avg_cart_value': 120,
                'affected_customers': 204,
                'z_score': 3.1,
                'drop_at_payment': 73,
                'mobile_pct': 67,
                'avg_cart_value': 114,
                'detection_method': 'z_score',
                'top_abandoned_categories': ['Electronics', 'Apparel', 'Home & Garden'],
            },
        },
        'overdue_invoices': {
            'title': 'B2B Invoice Collection Alert – ₹85K Overdue',
            'incident_type': 'overdue_invoices',
            'severity': 'high',
            'revenue_at_risk': Decimal('85000.00'),
            'anomaly_score': 3.8,
            'description': 'Enterprise invoice overdue amount has crossed critical threshold. 23 invoices totaling ₹85,000 are past due date.',
            'evidence': {
                'overdue_amount': 85000,
                'overdue_count': 23,
                'avg_days_overdue': 18,
                'max_days_overdue': 47,
                'affected_customers': 23,
                'top_customers': 5,
                'top_overdue_accounts': 5,
                'top_amount': 52000,
                'threshold_critical': 100000,
                'detection_method': 'threshold',
                'oldest_invoice_days': 47,
                'invoice_breakdown': {'30_days': 8, '15_30_days': 10, '0_15_days': 5},
            },
        },
    }

    config = configs[scenario]
    incident = Incident.objects.create(
        is_demo=True,
        demo_scenario=scenario,
        **config
    )
    return incident

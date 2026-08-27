"""
AgentOrchestrator: Coordinates the full Detect → Investigate → Simulate → Decide → Act → Verify → Learn workflow.
"""
from decimal import Decimal
from django.utils import timezone
import logging

from .anomaly_detector import AnomalyDetector
from .llm_service import LLMService
from .simulator import Simulator
from .decision_engine import DecisionEngine
from .action_executor import ActionExecutor
from .verification_engine import VerificationEngine
from .learning_engine import LearningEngine

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """
    The central orchestrator that coordinates all agent services.
    Implements the full Detect → Investigate → Simulate → Decide → Act → Verify → Learn workflow.
    """

    def __init__(self):
        self.detector = AnomalyDetector()
        self.llm = LLMService()
        self.simulator = Simulator()
        self.decision_engine = DecisionEngine()
        self.executor = ActionExecutor()
        self.verifier = VerificationEngine()
        self.learner = LearningEngine()

    # ─── DETECT ──────────────────────────────────────────────────────────────

    def detect_anomalies(self):
        """
        Run anomaly detection on recent business metrics.
        Creates Incident objects for detected anomalies.
        """
        from core.models import BusinessMetric, Incident
        from datetime import timedelta

        recent_metrics = BusinessMetric.objects.filter(
            timestamp__gte=timezone.now() - timedelta(hours=24)
        )

        anomalies = self.detector.detect_anomalies(recent_metrics)
        incidents = []

        for anomaly in anomalies:
            metric = anomaly['latest_metric']
            incident_type = self._map_metric_to_incident_type(anomaly['metric_type'])
            evidence = {
                'metric_type': anomaly['metric_type'],
                'current_value': anomaly['current_value'],
                'anomaly_score': anomaly['anomaly_score'],
                'detection_method': anomaly['detection_method'],
            }
            if 'z_score' in anomaly:
                evidence['z_score'] = anomaly['z_score']
                evidence['baseline_mean'] = anomaly['baseline_mean']

            revenue_at_risk = self.detector.calculate_revenue_at_risk(incident_type, evidence)

            incident = Incident.objects.create(
                title=self._generate_title(anomaly['metric_type'], anomaly['direction'], anomaly['severity']),
                incident_type=incident_type,
                severity=anomaly['severity'],
                status='detected',
                description=f"Anomaly detected: {anomaly['metric_type'].replace('_', ' ')} {anomaly['direction']} "
                            f"(score: {anomaly['anomaly_score']:.1f}σ)",
                evidence=evidence,
                affected_metric=anomaly['metric_type'],
                anomaly_score=anomaly['anomaly_score'],
                revenue_at_risk=Decimal(str(revenue_at_risk)),
            )
            incidents.append(incident)

        return incidents

    # ─── INVESTIGATE ─────────────────────────────────────────────────────────

    def investigate(self, incident):
        """Run LLM investigation on an incident"""
        incident.status = 'investigating'
        incident.save(update_fields=['status'])

        result = self.llm.investigate_incident(
            incident.incident_type,
            incident.evidence,
            incident.severity
        )

        incident.root_cause = result.get('root_cause', '')
        incident.ai_recommendation = result.get('recommendation', '')
        incident.status = 'simulating'
        incident.save(update_fields=['root_cause', 'ai_recommendation', 'status'])

        return result

    # ─── SIMULATE ────────────────────────────────────────────────────────────

    def simulate_actions(self, incident):
        """Run counterfactual simulation for an incident"""
        from core.models import SimulationResult

        # Clear old simulations
        incident.simulations.all().delete()

        results = self.simulator.simulate(incident)
        created = []

        for r in results:
            sim = SimulationResult.objects.create(
                incident=incident,
                action_type=r['action_type'],
                action_label=r['action_label'],
                estimated_recovery=Decimal(str(round(r['estimated_recovery'], 2))),
                recovery_percentage=r['recovery_percentage'],
                risk_score=r['risk_score'],
                confidence=r['confidence'],
                pros=r['pros'],
                cons=r['cons'],
                is_recommended=r['is_recommended'],
            )
            created.append(sim)

        incident.status = 'deciding'
        incident.save(update_fields=['status'])
        return created

    # ─── DECIDE ──────────────────────────────────────────────────────────────

    def decide_action(self, incident):
        """Decide and create an AgentAction for an incident"""
        from core.models import AgentAction

        sim_results = list(incident.simulations.values(
            'action_type', 'recovery_percentage', 'estimated_recovery',
            'risk_score', 'confidence', 'is_recommended'
        ))

        # Convert Decimals for decision engine
        for r in sim_results:
            r['estimated_recovery'] = float(r['estimated_recovery'])
            r['action_label'] = r.get('action_label', r['action_type'])

        decision = self.decision_engine.decide(incident, sim_results)

        action = AgentAction.objects.create(
            incident=incident,
            action_type=decision['action_type'],
            risk_level=decision['risk_level'],
            requires_approval=decision['requires_approval'],
            parameters=decision['parameters'],
            expected_recovery=Decimal(str(round(decision['expected_recovery'], 2))),
            expected_recovery_pct=decision['expected_recovery_pct'],
            confidence=decision['confidence'],
            reasoning=decision['reasoning'],
            status='awaiting_approval' if decision['requires_approval'] else 'approved',
        )

        incident.status = 'awaiting_approval' if decision['requires_approval'] else 'acting'
        incident.save(update_fields=['status'])

        return action

    # ─── ACT ─────────────────────────────────────────────────────────────────

    def execute_action(self, action):
        """Execute an approved action"""
        incident = action.incident
        result = self.executor.execute(action, incident)

        action.result = result
        action.status = 'executed'
        action.executed_at = timezone.now()
        action.save(update_fields=['result', 'status', 'executed_at'])

        recovered = Decimal(str(round(result.get('recovered_amount', 0), 2)))
        incident.recovered_revenue = recovered
        incident.status = 'verifying'
        incident.save(update_fields=['recovered_revenue', 'status'])

        return result

    # ─── VERIFY ──────────────────────────────────────────────────────────────

    def verify_outcome(self, incident, action):
        """Verify the outcome of an executed action"""
        result = self.verifier.verify(incident, action, action.result)

        # Update recovered revenue with verified actual
        incident.recovered_revenue = Decimal(str(round(result['actual_recovery'], 2)))
        incident.status = 'learning'
        if result['was_successful']:
            incident.status = 'resolved'
            incident.resolved_at = timezone.now()
        incident.save(update_fields=['recovered_revenue', 'status', 'resolved_at'])

        # Update action
        action.status = 'completed'
        action.save(update_fields=['status'])

        return result

    # ─── LEARN ───────────────────────────────────────────────────────────────

    def store_learning(self, incident, action, verification_result):
        """Store outcome and generate learning insight"""
        from core.models import OutcomeLearning

        insight = self.llm.generate_learning_insight(
            action.action_type,
            incident.incident_type,
            verification_result['predicted_recovery_pct'],
            verification_result['actual_recovery_pct'],
            verification_result['was_successful'],
        )

        outcome = OutcomeLearning.objects.create(
            incident=incident,
            action=action,
            predicted_recovery=Decimal(str(verification_result['predicted_recovery'])),
            actual_recovery=Decimal(str(verification_result['actual_recovery'])),
            predicted_recovery_pct=verification_result['predicted_recovery_pct'],
            actual_recovery_pct=verification_result['actual_recovery_pct'],
            was_successful=verification_result['was_successful'],
            accuracy_score=verification_result['accuracy_score'],
            insight=insight,
        )

        incident.status = 'closed'
        incident.save(update_fields=['status'])

        return outcome

    # ─── HELPERS ─────────────────────────────────────────────────────────────

    def _map_metric_to_incident_type(self, metric_type: str) -> str:
        mapping = {
            'payment_failure_rate': 'payment_failure_spike',
            'checkout_abandonment_rate': 'checkout_abandonment',
            'invoice_overdue_amount': 'overdue_invoices',
            'revenue_hourly': 'revenue_drop',
            'subscription_churn_rate': 'churn_spike',
            'refund_rate': 'refund_anomaly',
        }
        return mapping.get(metric_type, 'revenue_drop')

    def _generate_title(self, metric_type: str, direction: str, severity: str) -> str:
        type_labels = {
            'payment_failure_rate': 'Payment Failure Rate Spike',
            'checkout_abandonment_rate': 'Checkout Abandonment Surge',
            'invoice_overdue_amount': 'Overdue Invoice Accumulation',
            'revenue_hourly': 'Revenue Drop Detected',
            'subscription_churn_rate': 'Subscription Churn Spike',
            'refund_rate': 'Refund Rate Anomaly',
        }
        return type_labels.get(metric_type, f"{metric_type.replace('_', ' ').title()} {direction.title()}")

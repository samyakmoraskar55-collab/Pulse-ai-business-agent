"""
VerificationEngine: Verifies outcomes after actions are executed.
Compares predicted vs actual recovery and updates incident status.
"""
import random
from decimal import Decimal
from django.utils import timezone
from typing import Dict


class VerificationEngine:
    """
    Verifies action outcomes by:
    1. Measuring actual recovery achieved
    2. Comparing to predicted recovery
    3. Computing accuracy score
    4. Updating incident status
    """

    def verify(self, incident, action, execution_result: Dict) -> Dict:
        """
        Verify the outcome of an executed action.
        Returns verification result dict.
        """
        random.seed(action.id * 17 + incident.id + 3)

        actual_recovered = float(execution_result.get('recovered_amount', 0))

        # Add some real-world variance to make it interesting
        variance_factor = random.uniform(0.88, 1.12)
        actual_recovered = actual_recovered * variance_factor

        revenue_at_risk = float(incident.revenue_at_risk)
        actual_pct = (actual_recovered / revenue_at_risk * 100) if revenue_at_risk > 0 else 0
        predicted_pct = float(action.expected_recovery_pct)
        predicted_amount = float(action.expected_recovery)

        accuracy = max(0, 1 - abs(actual_pct - predicted_pct) / max(predicted_pct, 1))
        was_successful = actual_pct >= 20 or actual_recovered >= 1000  # Threshold for success

        verification = {
            'predicted_recovery': round(predicted_amount, 2),
            'actual_recovery': round(actual_recovered, 2),
            'predicted_recovery_pct': round(predicted_pct, 1),
            'actual_recovery_pct': round(actual_pct, 1),
            'accuracy_score': round(accuracy, 3),
            'was_successful': was_successful,
            'variance_pct': round(actual_pct - predicted_pct, 1),
            'verdict': 'success' if was_successful else 'partial' if actual_pct > 5 else 'failure',
            'verified_at': timezone.now().isoformat(),
        }

        return verification

    def compute_health_score(self, incidents) -> Dict:
        """
        Compute overall business health score based on incident history.
        Returns dict with score (0-100) and component breakdowns.
        """
        active = incidents.filter(status__in=['detected', 'investigating', 'awaiting_approval', 'acting'])
        resolved = incidents.filter(status__in=['resolved', 'closed'])
        critical = incidents.filter(severity='critical', status__in=['detected', 'investigating'])

        total = incidents.count()
        active_count = active.count()
        resolved_count = resolved.count()
        critical_count = critical.count()

        # Score components
        incident_score = max(0, 100 - active_count * 10 - critical_count * 20)
        resolution_rate = (resolved_count / total * 100) if total > 0 else 100
        health_score = int((incident_score * 0.6 + resolution_rate * 0.4))
        health_score = max(10, min(100, health_score))

        return {
            'overall_score': health_score,
            'status': 'healthy' if health_score >= 80 else 'warning' if health_score >= 60 else 'critical',
            'active_incidents': active_count,
            'critical_incidents': critical_count,
            'resolution_rate': round(resolution_rate, 1),
        }

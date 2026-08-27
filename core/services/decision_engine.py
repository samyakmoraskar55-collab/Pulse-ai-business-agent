"""
DecisionEngine: Decides which action to take based on simulation results,
risk tolerance, and incident severity. Determines if human approval is needed.
"""
from typing import Dict, List, Optional


class DecisionEngine:
    """
    Decides the best action to execute based on:
    - Simulation results (expected recovery, risk, confidence)
    - Incident severity
    - Risk tolerance thresholds
    - Human approval requirements
    """

    # Actions requiring human approval
    HIGH_RISK_ACTIONS = {'issue_refund', 'pause_subscription', 'escalate_to_human'}
    MEDIUM_RISK_ACTIONS = {'offer_discount', 'retry_payment'}
    AUTO_APPROVE_ACTIONS = {'send_reminder', 'flag_for_review', 'do_nothing', 'send_recovery_email'}

    # Approval thresholds by risk level
    APPROVAL_THRESHOLDS = {
        'critical': {'risk': 0.20},  # Approve high-risk actions in critical incidents
        'high': {'risk': 0.30},
        'medium': {'risk': 0.40},
        'low': {'risk': 0.50},
    }

    def decide(self, incident, simulation_results: List[Dict]) -> Dict:
        """
        Select the best action from simulation results.
        Returns: {'action_type', 'parameters', 'requires_approval', 'risk_level', 'reasoning'}
        """
        if not simulation_results:
            return self._default_decision(incident)

        # Find recommended action from simulation
        recommended = next((r for r in simulation_results if r['is_recommended']), simulation_results[0])

        action_type = recommended['action_type']
        risk = recommended['risk_score']
        severity = incident.severity

        requires_approval = self._requires_approval(action_type, risk, severity)
        risk_level = self._classify_risk(action_type, risk)

        parameters = self._build_parameters(action_type, incident, recommended)

        reasoning = (
            f"Selected '{recommended['action_label']}' with {recommended['confidence']*100:.0f}% confidence. "
            f"Expected recovery: {recommended['recovery_percentage']:.0f}% (${recommended['estimated_recovery']:,.0f}). "
            f"Risk score: {risk:.2f}. "
            f"{'Requires human approval due to financial impact.' if requires_approval else 'Cleared for auto-execution.'}"
        )

        return {
            'action_type': action_type,
            'parameters': parameters,
            'requires_approval': requires_approval,
            'risk_level': risk_level,
            'reasoning': reasoning,
            'expected_recovery': recommended['estimated_recovery'],
            'expected_recovery_pct': recommended['recovery_percentage'],
            'confidence': recommended['confidence'],
        }

    def _requires_approval(self, action_type: str, risk: float, severity: str) -> bool:
        """Determine if action needs human approval"""
        if action_type in self.HIGH_RISK_ACTIONS:
            return True
        if action_type in self.MEDIUM_RISK_ACTIONS:
            threshold = self.APPROVAL_THRESHOLDS.get(severity, {}).get('risk', 0.30)
            return risk > threshold
        return False

    def _classify_risk(self, action_type: str, risk: float) -> str:
        if action_type in self.HIGH_RISK_ACTIONS or risk > 0.35:
            return 'high'
        if action_type in self.MEDIUM_RISK_ACTIONS or risk > 0.20:
            return 'medium'
        return 'low'

    def _build_parameters(self, action_type: str, incident, sim_result: Dict) -> Dict:
        params = {}
        evidence = incident.evidence

        if action_type == 'retry_payment':
            params = {
                'failed_transactions': evidence.get('failed_transactions', 150),
                'retry_strategy': 'exponential_backoff',
                'max_retries': 3,
                'delay_seconds': 30,
            }
        elif action_type == 'offer_discount':
            params = {
                'discount_pct': 10,
                'valid_hours': 24,
                'target_segment': 'affected_customers',
                'coupon_code': f'RECOVER{incident.id}',
            }
        elif action_type == 'send_reminder':
            params = {
                'channel': 'email',
                'template': f'{incident.incident_type}_reminder',
                'personalized': True,
                'include_payment_link': True,
            }
        elif action_type == 'escalate_to_human':
            params = {
                'escalation_level': 'account_manager',
                'priority': incident.severity,
                'context': incident.title,
            }
        elif action_type == 'send_recovery_email':
            params = {
                'template': 'cart_recovery',
                'include_discount': False,
                'personalize': True,
            }

        return params

    def _default_decision(self, incident) -> Dict:
        return {
            'action_type': 'flag_for_review',
            'parameters': {'reason': 'No simulation results available'},
            'requires_approval': False,
            'risk_level': 'low',
            'reasoning': 'Defaulting to manual review due to insufficient simulation data.',
            'expected_recovery': 0,
            'expected_recovery_pct': 0,
            'confidence': 0.5,
        }

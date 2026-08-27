"""
ActionExecutor: Executes bounded, safe simulated actions.
All financial actions are simulated - no real money is moved.
"""
import random
from decimal import Decimal
from django.utils import timezone
from typing import Dict


class ActionExecutor:
    """
    Executes agent actions in a safe, bounded simulation environment.
    Each action returns a detailed result dict with outcome metrics.
    All financial operations are simulated.
    """

    def execute(self, action, incident) -> Dict:
        """
        Execute an approved action and return the result.
        """
        random.seed(action.id * 13 + incident.id)  # Deterministic per action

        executor_map = {
            'retry_payment': self._execute_retry_payment,
            'offer_discount': self._execute_offer_discount,
            'send_reminder': self._execute_send_reminder,
            'escalate_to_human': self._execute_escalate,
            'send_recovery_email': self._execute_recovery_email,
            'issue_refund': self._execute_refund,
            'flag_for_review': self._execute_flag,
            'do_nothing': self._execute_do_nothing,
            'pause_subscription': self._execute_pause_subscription,
        }

        executor = executor_map.get(action.action_type, self._execute_default)
        result = executor(action, incident)
        result['simulated'] = True
        result['executed_at'] = timezone.now().isoformat()
        return result

    def _execute_retry_payment(self, action, incident) -> Dict:
        params = action.parameters
        total = params.get('failed_transactions', 150)
        success_rate = random.uniform(0.58, 0.72)
        recovered = int(total * success_rate)
        avg_value = incident.evidence.get('avg_transaction_value', 150)
        recovered_amount = recovered * avg_value

        return {
            'action': 'retry_payment',
            'status': 'completed',
            'transactions_retried': total,
            'transactions_recovered': recovered,
            'success_rate': round(success_rate * 100, 1),
            'recovered_amount': round(recovered_amount, 2),
            'message': f"Retried {total} failed transactions. {recovered} recovered ({success_rate*100:.1f}% success rate). ${recovered_amount:,.2f} recovered.",
            'details': {
                'retry_strategy': params.get('retry_strategy', 'exponential_backoff'),
                'gateway_switched': True,
                'avg_retry_time_ms': random.randint(450, 800),
            }
        }

    def _execute_offer_discount(self, action, incident) -> Dict:
        params = action.parameters
        discount_pct = params.get('discount_pct', 10)
        coupon = params.get('coupon_code', f'RECOVER{incident.id}')
        affected = incident.evidence.get('affected_customers', 200)
        sent = int(affected * random.uniform(0.85, 0.95))
        conversion_rate = random.uniform(0.22, 0.38)
        converted = int(sent * conversion_rate)
        avg_value = incident.evidence.get('avg_transaction_value', 120) * (1 - discount_pct/100)
        recovered_amount = converted * avg_value

        return {
            'action': 'offer_discount',
            'status': 'completed',
            'emails_sent': sent,
            'conversions': converted,
            'conversion_rate': round(conversion_rate * 100, 1),
            'discount_applied': f"{discount_pct}%",
            'coupon_code': coupon,
            'recovered_amount': round(recovered_amount, 2),
            'message': f"Sent {discount_pct}% discount to {sent} customers. {converted} converted ({conversion_rate*100:.1f}%). ${recovered_amount:,.2f} recovered.",
            'details': {
                'coupon_code': coupon,
                'valid_hours': params.get('valid_hours', 24),
                'open_rate': round(random.uniform(0.35, 0.55) * 100, 1),
            }
        }

    def _execute_send_reminder(self, action, incident) -> Dict:
        params = action.parameters
        affected = incident.evidence.get('affected_customers', 100)
        overdue_count = incident.evidence.get('overdue_count', affected)
        sent = min(affected, overdue_count)
        response_rate = random.uniform(0.25, 0.45)
        responded = int(sent * response_rate)
        recovery_pct = random.uniform(0.35, 0.55)
        recovered_amount = float(incident.revenue_at_risk) * recovery_pct

        return {
            'action': 'send_reminder',
            'status': 'completed',
            'reminders_sent': sent,
            'responses': responded,
            'response_rate': round(response_rate * 100, 1),
            'channel': params.get('channel', 'email'),
            'recovered_amount': round(recovered_amount, 2),
            'message': f"Sent {sent} payment reminders via {params.get('channel', 'email')}. {responded} responded. ${recovered_amount:,.2f} expected recovery.",
            'details': {
                'template': params.get('template', 'standard_reminder'),
                'personalized': params.get('personalized', True),
                'avg_open_rate': round(random.uniform(0.40, 0.62) * 100, 1),
            }
        }

    def _execute_escalate(self, action, incident) -> Dict:
        params = action.parameters
        top_accounts = incident.evidence.get('top_overdue_accounts', 5)
        return {
            'action': 'escalate_to_human',
            'status': 'completed',
            'escalated_to': params.get('escalation_level', 'account_manager'),
            'accounts_flagged': top_accounts,
            'priority': params.get('priority', incident.severity),
            'recovered_amount': 0,  # Pending human follow-up
            'message': f"Escalated {top_accounts} accounts to {params.get('escalation_level', 'account manager')}. Awaiting human follow-up.",
            'details': {
                'ticket_created': True,
                'ticket_id': f"ESC-{incident.id:04d}",
                'expected_follow_up': '24 hours',
            }
        }

    def _execute_recovery_email(self, action, incident) -> Dict:
        params = action.parameters
        abandoned = incident.evidence.get('daily_checkouts', 300)
        sent = int(abandoned * random.uniform(0.70, 0.85))
        conversion_rate = random.uniform(0.15, 0.28)
        converted = int(sent * conversion_rate)
        avg_cart = incident.evidence.get('avg_cart_value', 120)
        recovered_amount = converted * avg_cart

        return {
            'action': 'send_recovery_email',
            'status': 'completed',
            'emails_sent': sent,
            'conversions': converted,
            'conversion_rate': round(conversion_rate * 100, 1),
            'recovered_amount': round(recovered_amount, 2),
            'message': f"Sent cart recovery emails to {sent} customers. {converted} returned to complete purchase. ${recovered_amount:,.2f} recovered.",
            'details': {'template': 'cart_recovery_v2', 'personalized': True}
        }

    def _execute_refund(self, action, incident) -> Dict:
        params = action.parameters
        refund_count = incident.evidence.get('refund_count', 50)
        avg_value = incident.evidence.get('avg_transaction_value', 150)
        total_refunded = refund_count * avg_value
        return {
            'action': 'issue_refund',
            'status': 'completed',
            'refunds_issued': refund_count,
            'total_refunded': total_refunded,
            'recovered_amount': 0,
            'message': f"Issued {refund_count} refunds totaling ${total_refunded:,.2f}. Customer satisfaction preserved.",
            'details': {'processing_time': '1-3 business days'}
        }

    def _execute_flag(self, action, incident) -> Dict:
        return {
            'action': 'flag_for_review',
            'status': 'completed',
            'flagged': True,
            'recovered_amount': 0,
            'message': f"Incident flagged for manual review by operations team.",
            'details': {'review_queue': 'ops-priority', 'flag_id': f"FLAG-{incident.id:04d}"}
        }

    def _execute_do_nothing(self, action, incident) -> Dict:
        return {
            'action': 'do_nothing',
            'status': 'completed',
            'monitoring': True,
            'recovered_amount': 0,
            'message': "Monitoring mode activated. No intervention taken. Will re-evaluate in 2 hours.",
            'details': {'next_check': '2 hours', 'alert_threshold': 'current + 10%'}
        }

    def _execute_pause_subscription(self, action, incident) -> Dict:
        count = incident.evidence.get('at_risk_subscriptions', 50)
        return {
            'action': 'pause_subscription',
            'status': 'completed',
            'subscriptions_paused': count,
            'recovered_amount': 0,
            'message': f"Paused {count} at-risk subscriptions pending payment resolution.",
            'details': {'pause_duration': '7 days', 'reactivation': 'automatic on payment'}
        }

    def _execute_default(self, action, incident) -> Dict:
        return {
            'action': action.action_type,
            'status': 'completed',
            'recovered_amount': float(incident.revenue_at_risk) * 0.3,
            'message': f"Action {action.action_type} executed successfully.",
            'details': {}
        }

"""
Simulator: Counterfactual action simulator that compares possible actions
and estimates expected recovery, risk, and confidence.
"""
from decimal import Decimal
from typing import List, Dict
from django.utils import timezone


class Simulator:
    """
    Counterfactual Action Simulator
    Compares possible actions and estimates:
    - Expected recovery amount and percentage
    - Risk score (0-1)
    - Confidence score (0-1)
    - Pros and cons
    """

    # Action simulation parameters by incident type
    SIMULATION_CONFIGS = {
        'payment_failure_spike': {
            'retry_payment': {
                'label': 'Retry Failed Payments',
                'recovery_pct_range': (55, 75),
                'risk': 0.15,
                'confidence': 0.87,
                'pros': ['Direct recovery of failed transactions', 'No customer friction', 'Immediate effect'],
                'cons': ['May re-fail on same gateway issue', 'Requires gateway availability'],
            },
            'offer_discount': {
                'label': 'Offer Recovery Discount',
                'recovery_pct_range': (30, 45),
                'risk': 0.20,
                'confidence': 0.72,
                'pros': ['Incentivizes manual payment retry', 'Improves customer goodwill'],
                'cons': ['Reduces revenue per transaction', 'May create discount dependency'],
            },
            'do_nothing': {
                'label': 'Do Nothing (Monitor)',
                'recovery_pct_range': (10, 20),
                'risk': 0.05,
                'confidence': 0.95,
                'pros': ['No operational cost', 'Avoids over-intervention'],
                'cons': ['Revenue remains at risk', 'Customers may churn', 'Issue may worsen'],
            },
            'send_reminder': {
                'label': 'Send Payment Reminder',
                'recovery_pct_range': (20, 35),
                'risk': 0.10,
                'confidence': 0.78,
                'pros': ['Low cost', 'Directly notifies affected customers'],
                'cons': ['Requires customer action', 'Slower than automated retry'],
            },
        },
        'checkout_abandonment': {
            'offer_discount': {
                'label': 'Email Discount Campaign (10%)',
                'recovery_pct_range': (25, 40),
                'risk': 0.25,
                'confidence': 0.80,
                'pros': ['High conversion rate for price-sensitive users', 'Easy to execute'],
                'cons': ['Reduces average order value', 'May train users to abandon for discounts'],
            },
            'send_reminder': {
                'label': 'Cart Recovery Email',
                'recovery_pct_range': (15, 28),
                'risk': 0.05,
                'confidence': 0.85,
                'pros': ['Low cost', 'No revenue reduction', 'Industry-standard tactic'],
                'cons': ['Lower conversion than discount', 'Requires email permission'],
            },
            'do_nothing': {
                'label': 'Do Nothing (Monitor)',
                'recovery_pct_range': (5, 12),
                'risk': 0.05,
                'confidence': 0.90,
                'pros': ['No cost', 'Some users return organically'],
                'cons': ['Most carts never recovered', 'Continues to lose revenue'],
            },
            'retry_payment': {
                'label': 'Simplify Checkout Flow',
                'recovery_pct_range': (18, 30),
                'risk': 0.30,
                'confidence': 0.65,
                'pros': ['Long-term improvement', 'Reduces future abandonment'],
                'cons': ['Takes time to implement', 'Requires engineering resources'],
            },
        },
        'overdue_invoices': {
            'send_reminder': {
                'label': 'Automated Payment Reminders',
                'recovery_pct_range': (40, 60),
                'risk': 0.10,
                'confidence': 0.88,
                'pros': ['Low cost', 'Scalable', 'Professional approach'],
                'cons': ['Slower collection', 'May be ignored by chronic late payers'],
            },
            'offer_discount': {
                'label': 'Early Payment Discount (2%)',
                'recovery_pct_range': (55, 72),
                'risk': 0.15,
                'confidence': 0.82,
                'pros': ['Incentivizes immediate payment', 'Preserves relationships'],
                'cons': ['Slight revenue reduction', 'Sets discount precedent'],
            },
            'escalate_to_human': {
                'label': 'Escalate to Account Manager',
                'recovery_pct_range': (65, 85),
                'risk': 0.20,
                'confidence': 0.75,
                'pros': ['Highest collection rate', 'Addresses relationship issues'],
                'cons': ['High cost (staff time)', 'May strain relationships'],
            },
            'do_nothing': {
                'label': 'Do Nothing (Monitor)',
                'recovery_pct_range': (8, 15),
                'risk': 0.05,
                'confidence': 0.92,
                'pros': ['No cost'],
                'cons': ['Invoices will age further', 'Write-off risk increases', 'Cash flow impact'],
            },
        },
        'revenue_drop': {
            'send_reminder': {
                'label': 'Re-engagement Campaign',
                'recovery_pct_range': (20, 35),
                'risk': 0.15,
                'confidence': 0.72,
                'pros': ['Targets churned users directly', 'Measurable impact'],
                'cons': ['Results take 1-2 weeks', 'Requires content creation'],
            },
            'offer_discount': {
                'label': 'Promotional Campaign',
                'recovery_pct_range': (30, 50),
                'risk': 0.30,
                'confidence': 0.70,
                'pros': ['Quick revenue boost', 'Attracts price-sensitive segment'],
                'cons': ['Reduces margins', 'Temporary effect'],
            },
            'do_nothing': {
                'label': 'Do Nothing (Monitor)',
                'recovery_pct_range': (5, 15),
                'risk': 0.05,
                'confidence': 0.85,
                'pros': ['Wait for organic recovery', 'No cost'],
                'cons': ['Revenue continues to decline', 'Misses recovery window'],
            },
        },
        'churn_spike': {
            'offer_discount': {
                'label': 'Retention Discount Offer',
                'recovery_pct_range': (35, 55),
                'risk': 0.25,
                'confidence': 0.78,
                'pros': ['High retention rate for price-sensitive users', 'Immediate action'],
                'cons': ['Reduces LTV', 'May not address root cause'],
            },
            'send_reminder': {
                'label': 'Win-back Email Campaign',
                'recovery_pct_range': (20, 35),
                'risk': 0.10,
                'confidence': 0.80,
                'pros': ['Low cost', 'Highlights value proposition'],
                'cons': ['Lower conversion without incentive'],
            },
            'do_nothing': {
                'label': 'Do Nothing (Monitor)',
                'recovery_pct_range': (5, 10),
                'risk': 0.05,
                'confidence': 0.90,
                'pros': ['No cost'],
                'cons': ['Churn compounds over time', 'LTV loss is permanent'],
            },
        },
    }

    DEFAULT_ACTIONS = {
        'retry_payment': {'label': 'Retry Payment', 'recovery_pct_range': (30, 50), 'risk': 0.20, 'confidence': 0.70, 'pros': ['Direct action'], 'cons': ['May fail again']},
        'offer_discount': {'label': 'Offer Discount', 'recovery_pct_range': (25, 40), 'risk': 0.25, 'confidence': 0.72, 'pros': ['Incentivizes action'], 'cons': ['Reduces revenue']},
        'send_reminder': {'label': 'Send Reminder', 'recovery_pct_range': (15, 30), 'risk': 0.10, 'confidence': 0.75, 'pros': ['Low cost'], 'cons': ['Requires user action']},
        'do_nothing': {'label': 'Do Nothing', 'recovery_pct_range': (5, 10), 'risk': 0.05, 'confidence': 0.90, 'pros': ['No risk'], 'cons': ['No recovery']},
    }

    def simulate(self, incident) -> List[Dict]:
        """
        Run counterfactual simulation for an incident.
        Returns list of simulation results sorted by risk-adjusted expected value.
        """
        import random
        random.seed(incident.id * 7)  # Deterministic per incident

        configs = self.SIMULATION_CONFIGS.get(incident.incident_type, {})
        if not configs:
            configs = self.DEFAULT_ACTIONS

        revenue_at_risk = float(incident.revenue_at_risk)
        results = []

        best_ev = -1
        best_action = None

        for action_type, config in configs.items():
            low, high = config['recovery_pct_range']
            # Add small variance per incident
            variance = random.uniform(-3, 3)
            recovery_pct = round(((low + high) / 2) + variance, 1)
            recovery_pct = max(low - 2, min(high + 2, recovery_pct))

            estimated_recovery = round(revenue_at_risk * (recovery_pct / 100), 2)
            risk = config['risk']
            confidence = config['confidence']
            risk_adjusted_ev = estimated_recovery * confidence * (1 - risk * 0.5)

            result = {
                'action_type': action_type,
                'action_label': config['label'],
                'estimated_recovery': estimated_recovery,
                'recovery_percentage': recovery_pct,
                'risk_score': risk,
                'confidence': confidence,
                'pros': config['pros'],
                'cons': config['cons'],
                'is_recommended': False,
                'risk_adjusted_ev': risk_adjusted_ev,
            }
            results.append(result)

            if risk_adjusted_ev > best_ev:
                best_ev = risk_adjusted_ev
                best_action = action_type

        # Mark recommended
        for r in results:
            r['is_recommended'] = (r['action_type'] == best_action)

        # Sort by risk-adjusted expected value (best first)
        results.sort(key=lambda x: x['risk_adjusted_ev'], reverse=True)
        return results

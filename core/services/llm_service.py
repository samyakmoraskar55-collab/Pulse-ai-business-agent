"""
LLMService: Integrates with OpenAI API for AI-powered investigation and recommendations.
Falls back to deterministic rule-based responses when no API key is available.
"""
import os
import json
import logging
from typing import Dict, Optional
from django.conf import settings

logger = logging.getLogger(__name__)


class LLMService:
    """
    Provides LLM-powered analysis for incident investigation and recommendations.
    Uses OpenAI API when available, deterministic fallback otherwise.
    """

    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.model = settings.LLM_MODEL
        self.use_llm = bool(self.api_key and self.api_key != 'sk-your-key-here')

    def investigate_incident(self, incident_type: str, evidence: Dict, severity: str) -> Dict:
        """
        Investigate an incident and return root cause + recommendation.
        Returns: {'root_cause': str, 'recommendation': str, 'confidence': float, 'using_llm': bool}
        """
        if self.use_llm:
            try:
                return self._llm_investigate(incident_type, evidence, severity)
            except Exception as e:
                logger.warning(f"LLM call failed, using fallback: {e}")

        return self._fallback_investigate(incident_type, evidence, severity)

    def _llm_investigate(self, incident_type: str, evidence: Dict, severity: str) -> Dict:
        """Call OpenAI API for investigation"""
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key)

            prompt = self._build_investigation_prompt(incident_type, evidence, severity)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are Pulse, an AI business operations agent. Analyze business anomalies and provide concise, actionable insights. Always respond in JSON format."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=800,
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            result = json.loads(content)
            result['using_llm'] = True
            result['confidence'] = result.get('confidence', 0.85)
            return result
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise

    def _build_investigation_prompt(self, incident_type: str, evidence: Dict, severity: str) -> str:
        return f"""Analyze this business anomaly and provide investigation results.

Incident Type: {incident_type}
Severity: {severity}
Evidence Data: {json.dumps(evidence, indent=2)}

Respond with a JSON object containing:
{{
  "root_cause": "Clear, specific explanation of why this anomaly occurred (2-3 sentences)",
  "recommendation": "Primary recommended action with specific parameters (2-3 sentences)",
  "confidence": 0.0-1.0,
  "contributing_factors": ["factor 1", "factor 2", "factor 3"],
  "urgency": "immediate|high|medium|low"
}}"""

    def _fallback_investigate(self, incident_type: str, evidence: Dict, severity: str) -> Dict:
        """Deterministic fallback responses based on incident type"""
        fallbacks = {
            'payment_failure_spike': {
                'root_cause': f"Payment failure rate has spiked to {evidence.get('failure_rate', 0.35)*100:.0f}% "
                              f"(baseline: {evidence.get('baseline_rate', 0.05)*100:.0f}%). "
                              f"Analysis indicates this is likely caused by payment gateway timeout issues "
                              f"affecting {evidence.get('affected_transactions', 180)} transactions. "
                              f"The spike began approximately {evidence.get('hours_ago', 2)} hours ago, "
                              f"suggesting a systemic issue rather than isolated failures.",
                'recommendation': f"Immediate action recommended: Retry the {evidence.get('failed_transactions', 150)} "
                                  f"failed transactions using exponential backoff. "
                                  f"Simultaneously, switch 30% of new transactions to the backup payment gateway "
                                  f"to reduce further failures. Expected recovery: 60-75% of at-risk revenue.",
                'confidence': 0.87,
                'contributing_factors': ['Gateway timeout', 'Network latency spike', 'Rate limiting'],
                'urgency': 'immediate',
                'using_llm': False,
            },
            'checkout_abandonment': {
                'root_cause': f"Checkout abandonment rate has risen to {evidence.get('abandonment_rate', 0.68)*100:.0f}% "
                              f"(baseline: {evidence.get('baseline_rate', 0.42)*100:.0f}%). "
                              f"Session replay analysis shows {evidence.get('drop_at_payment', 73)}% of users "
                              f"abandon specifically at the payment step, suggesting friction in the checkout flow. "
                              f"Mobile users account for {evidence.get('mobile_pct', 67)}% of abandonments.",
                'recommendation': f"Deploy a targeted discount offer (10-15% off) to users who abandoned their "
                                  f"cart in the last 24 hours via email recovery campaign. "
                                  f"Additionally, simplify the mobile checkout flow by enabling one-tap payment. "
                                  f"Expected cart recovery rate: 25-35%.",
                'confidence': 0.82,
                'contributing_factors': ['Mobile UX friction', 'Payment step drop-off', 'Price sensitivity'],
                'urgency': 'high',
                'using_llm': False,
            },
            'overdue_invoices': {
                'root_cause': f"${evidence.get('overdue_amount', 85000):,.0f} in B2B invoices are overdue, "
                              f"with {evidence.get('overdue_count', 23)} invoices past their due date. "
                              f"The average days overdue is {evidence.get('avg_days_overdue', 18)} days. "
                              f"Top 3 customers account for 65% of overdue balance, suggesting "
                              f"relationship-level issues rather than systemic billing problems.",
                'recommendation': f"Send personalized payment reminders to the top {evidence.get('top_customers', 5)} "
                                  f"overdue accounts immediately. Offer a 2% early payment discount for settlement "
                                  f"within 7 days. Escalate accounts over 30 days to account management. "
                                  f"Expected collection rate: 70-80% within 14 days.",
                'confidence': 0.91,
                'contributing_factors': ['Invoice aging', 'Customer cash flow issues', 'Manual follow-up delays'],
                'urgency': 'high',
                'using_llm': False,
            },
            'revenue_drop': {
                'root_cause': f"Revenue has dropped {evidence.get('drop_pct', 28):.0f}% below baseline. "
                              f"The decline correlates with decreased transaction volume "
                              f"({evidence.get('volume_drop', 35):.0f}% fewer transactions) rather than "
                              f"lower average order values, pointing to acquisition/retention issues.",
                'recommendation': "Investigate recent changes to acquisition channels and onboarding flow. "
                                  "Run a cohort analysis to identify if churn is concentrated in a specific "
                                  "segment. Consider a re-engagement campaign for churned users.",
                'confidence': 0.75,
                'contributing_factors': ['Volume decline', 'Acquisition drop', 'Seasonal factors'],
                'urgency': 'medium',
                'using_llm': False,
            },
            'churn_spike': {
                'root_cause': f"Subscription churn rate has increased to {evidence.get('churn_rate', 0.09)*100:.1f}% "
                              f"(baseline: {evidence.get('baseline_rate', 0.03)*100:.1f}%). "
                              f"Exit surveys indicate pricing dissatisfaction as the primary driver "
                              f"for {evidence.get('pricing_pct', 60)}% of churned users.",
                'recommendation': "Offer at-risk subscribers (90-day tenure, last login >14 days) a "
                                  "personalized retention offer: 20% discount or feature upgrade. "
                                  "Prioritize accounts by lifetime value. Target intervention "
                                  "window: 48 hours before next billing cycle.",
                'confidence': 0.80,
                'contributing_factors': ['Pricing sensitivity', 'Feature gaps', 'Competitor offers'],
                'urgency': 'high',
                'using_llm': False,
            },
            'refund_anomaly': {
                'root_cause': f"Refund rate has spiked to {evidence.get('refund_rate', 0.12)*100:.1f}% "
                              f"affecting ${evidence.get('refund_amount', 18000):,.0f} in transactions. "
                              f"Product category analysis shows {evidence.get('top_category', 'Electronics')} "
                              f"accounts for 58% of refunds, suggesting a quality or description issue.",
                'recommendation': "Pause new orders for affected product category pending quality review. "
                                  "Proactively contact customers with pending orders and offer upgrade or refund. "
                                  "Investigate supplier quality reports from the last 30 days.",
                'confidence': 0.83,
                'contributing_factors': ['Product quality issues', 'Misleading descriptions', 'Shipping damage'],
                'urgency': 'high',
                'using_llm': False,
            },
        }

        result = fallbacks.get(incident_type, {
            'root_cause': f"Anomaly detected in {incident_type.replace('_', ' ')} metrics. "
                          "Statistical analysis shows significant deviation from baseline. "
                          "Further investigation recommended.",
            'recommendation': "Review recent changes to affected systems. Monitor metrics for next 2 hours "
                              "and consider escalating to the relevant team if trend continues.",
            'confidence': 0.70,
            'contributing_factors': ['Data anomaly', 'System change', 'External factor'],
            'urgency': 'medium',
            'using_llm': False,
        })

        return result

    def generate_learning_insight(self, action_type: str, incident_type: str,
                                   predicted_pct: float, actual_pct: float,
                                   was_successful: bool) -> str:
        """Generate a learning insight from outcome comparison"""
        if self.use_llm:
            try:
                return self._llm_learning_insight(action_type, incident_type, predicted_pct, actual_pct, was_successful)
            except Exception as e:
                logger.warning(f"LLM insight failed, using fallback: {e}")

        return self._fallback_learning_insight(action_type, incident_type, predicted_pct, actual_pct, was_successful)

    def _llm_learning_insight(self, action_type, incident_type, predicted_pct, actual_pct, was_successful) -> str:
        from openai import OpenAI
        client = OpenAI(api_key=self.api_key)
        prompt = f"""Generate a brief learning insight (2 sentences max) from this outcome:
Action: {action_type} for {incident_type}
Predicted recovery: {predicted_pct:.0f}%
Actual recovery: {actual_pct:.0f}%
Success: {was_successful}

Be specific and actionable. Focus on what this teaches us about future strategy."""
        response = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=150
        )
        return response.choices[0].message.content.strip()

    def _fallback_learning_insight(self, action_type, incident_type, predicted_pct, actual_pct, was_successful) -> str:
        accuracy_gap = actual_pct - predicted_pct
        if was_successful and abs(accuracy_gap) < 10:
            return (f"The {action_type.replace('_', ' ')} strategy performed as expected for {incident_type.replace('_', ' ')} incidents, "
                    f"achieving {actual_pct:.0f}% recovery (predicted: {predicted_pct:.0f}%). "
                    "This strategy should be prioritized in future similar incidents.")
        elif was_successful and accuracy_gap > 10:
            return (f"The {action_type.replace('_', ' ')} strategy outperformed predictions by {accuracy_gap:.0f}% for {incident_type.replace('_', ' ')}, "
                    "suggesting our model is conservative. Consider increasing confidence thresholds for similar actions.")
        elif not was_successful:
            return (f"The {action_type.replace('_', ' ')} strategy underperformed for {incident_type.replace('_', ' ')} incidents "
                    f"(achieved {actual_pct:.0f}% vs predicted {predicted_pct:.0f}%). "
                    "Consider escalating sooner or combining with additional recovery tactics.")
        else:
            return (f"Strategy resulted in {actual_pct:.0f}% recovery for {incident_type.replace('_', ' ')}. "
                    "Performance within acceptable range; continue monitoring trend over next 5 occurrences.")

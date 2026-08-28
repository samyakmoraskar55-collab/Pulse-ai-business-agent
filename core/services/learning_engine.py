"""
LearningEngine: Analyzes historical outcomes and generates statistical insights.
Implements the Outcome Learning Loop.
"""
from typing import Dict, List
from django.db.models import Avg, Count, Sum, Q


class LearningEngine:
    """
    Outcome Learning Loop Engine.
    
    Analyzes historical outcomes to:
    1. Compute strategy performance statistics
    2. Generate insights about what works best
    3. Provide recommendations based on historical data
    """

    def get_learning_insights(self) -> Dict:
        """
        Generate comprehensive learning insights from historical outcomes.
        """
        from core.models import OutcomeLearning, AgentAction, Incident

        outcomes = OutcomeLearning.objects.all()
        total = outcomes.count()

        if total == 0:
            return self._empty_insights()

        # Overall statistics
        successful = outcomes.filter(was_successful=True).count()
        success_rate = (successful / total * 100) if total > 0 else 0

        avg_accuracy = outcomes.aggregate(avg=Avg('accuracy_score'))['avg'] or 0
        total_recovered = outcomes.aggregate(total=Sum('actual_recovery'))['total'] or 0

        # Strategy performance breakdown
        strategy_stats = self._compute_strategy_stats(outcomes)

        # Incident type breakdown
        incident_stats = self._compute_incident_type_stats(outcomes)

        # Prediction accuracy trend
        accuracy_trend = self._compute_accuracy_trend(outcomes)

        # Top insights
        insights = self._generate_insights(strategy_stats, incident_stats, success_rate)

        return {
            'summary': {
                'total_outcomes': total,
                'success_rate': round(success_rate, 1),
                'avg_accuracy': round(avg_accuracy * 100, 1),
                'total_recovered': round(float(total_recovered), 2),
                'successful_actions': successful,
            },
            'strategy_performance': strategy_stats,
            'incident_type_performance': incident_stats,
            'accuracy_trend': accuracy_trend,
            'key_insights': insights,
        }

    def _compute_strategy_stats(self, outcomes) -> List[Dict]:
        """Compute per-action-type statistics"""
        action_types = outcomes.values_list('action_type', flat=True).distinct()
        stats = []

        action_labels = {
            'retry_payment': 'Retry Payment',
            'offer_discount': 'Offer Discount',
            'send_reminder': 'Send Reminder',
            'escalate_to_human': 'Escalate to Human',
            'send_recovery_email': 'Recovery Email',
            'do_nothing': 'Do Nothing',
            'flag_for_review': 'Flag for Review',
        }

        for action_type in action_types:
            action_outcomes = outcomes.filter(action_type=action_type)
            count = action_outcomes.count()
            successful = action_outcomes.filter(was_successful=True).count()
            avg_recovery = action_outcomes.aggregate(avg=Avg('actual_recovery_pct'))['avg'] or 0
            avg_accuracy = action_outcomes.aggregate(avg=Avg('accuracy_score'))['avg'] or 0
            total_recovered = action_outcomes.aggregate(total=Sum('actual_recovery'))['total'] or 0

            stats.append({
                'action_type': action_type,
                'action_label': action_labels.get(action_type, action_type.replace('_', ' ').title()),
                'count': count,
                'success_rate': round((successful / count * 100) if count > 0 else 0, 1),
                'avg_recovery_pct': round(avg_recovery, 1),
                'avg_accuracy': round(avg_accuracy * 100, 1),
                'total_recovered': round(float(total_recovered), 2),
            })

        return sorted(stats, key=lambda x: x['success_rate'], reverse=True)

    def _compute_incident_type_stats(self, outcomes) -> List[Dict]:
        """Compute per-incident-type statistics"""
        incident_types = outcomes.values_list('incident_type', flat=True).distinct()
        stats = []

        type_labels = {
            'payment_failure_spike': 'Payment Failure Spike',
            'checkout_abandonment': 'Checkout Abandonment',
            'overdue_invoices': 'Overdue Invoices',
            'revenue_drop': 'Revenue Drop',
            'churn_spike': 'Churn Spike',
            'refund_anomaly': 'Refund Anomaly',
        }

        for inc_type in incident_types:
            type_outcomes = outcomes.filter(incident_type=inc_type)
            count = type_outcomes.count()
            successful = type_outcomes.filter(was_successful=True).count()
            avg_recovery = type_outcomes.aggregate(avg=Avg('actual_recovery_pct'))['avg'] or 0
            total_recovered = type_outcomes.aggregate(total=Sum('actual_recovery'))['total'] or 0

            # Best strategy for this incident type
            best_strategy = self._find_best_strategy(type_outcomes)

            stats.append({
                'incident_type': inc_type,
                'type_label': type_labels.get(inc_type, inc_type.replace('_', ' ').title()),
                'count': count,
                'success_rate': round((successful / count * 100) if count > 0 else 0, 1),
                'avg_recovery_pct': round(avg_recovery, 1),
                'total_recovered': round(float(total_recovered), 2),
                'best_strategy': best_strategy,
            })

        return sorted(stats, key=lambda x: x['total_recovered'], reverse=True)

    def _find_best_strategy(self, outcomes) -> str:
        """Find the best performing strategy for a set of outcomes"""
        action_types = outcomes.values_list('action_type', flat=True).distinct()
        best = None
        best_rate = -1

        for action_type in action_types:
            type_outcomes = outcomes.filter(action_type=action_type)
            count = type_outcomes.count()
            if count == 0:
                continue
            successful = type_outcomes.filter(was_successful=True).count()
            rate = successful / count
            if rate > best_rate:
                best_rate = rate
                best = action_type

        return best.replace('_', ' ').title() if best else 'N/A'

    def _compute_accuracy_trend(self, outcomes) -> List[Dict]:
        """Compute accuracy over time (last 10 outcomes)"""
        recent = outcomes.order_by('-created_at')[:10]
        trend = []
        for i, outcome in enumerate(reversed(list(recent))):
            trend.append({
                'index': i + 1,
                'accuracy': round(outcome.accuracy_score * 100, 1),
                'successful': outcome.was_successful,
                'action_type': outcome.action_type,
                'incident_type': outcome.incident_type,
                'date': outcome.created_at.strftime('%m/%d'),
            })
        return trend

    def _generate_insights(self, strategy_stats: List[Dict], incident_stats: List[Dict], success_rate: float) -> List[Dict]:
        """Generate key learning insights"""
        insights = []

        if strategy_stats:
            best_strategy = strategy_stats[0]
            insights.append({
                'type': 'best_strategy',
                'icon': '🏆',
                'title': f"Best Strategy: {best_strategy['action_label']}",
                'description': f"{best_strategy['action_label']} has the highest success rate at {best_strategy['success_rate']:.0f}% "
                               f"with average {best_strategy['avg_recovery_pct']:.0f}% revenue recovery.",
                'metric': f"{best_strategy['success_rate']:.0f}% success",
            })

            worst_strategy = strategy_stats[-1] if len(strategy_stats) > 1 else None
            if worst_strategy and worst_strategy['success_rate'] < 50:
                insights.append({
                    'type': 'underperforming',
                    'icon': '⚠️',
                    'title': f"Low-Performing Strategy: {worst_strategy['action_label']}",
                    'description': f"{worst_strategy['action_label']} has only {worst_strategy['success_rate']:.0f}% success rate. "
                                   "Consider combining with other actions or escalating sooner.",
                    'metric': f"{worst_strategy['success_rate']:.0f}% success",
                })

        if incident_stats:
            most_recovered = incident_stats[0]
            insights.append({
                'type': 'revenue_impact',
                'icon': '💰',
                'title': f"Highest Impact: {most_recovered['type_label']}",
                'description': f"{most_recovered['type_label']} incidents have generated the most recovery: "
                               f"₹{most_recovered['total_recovered']:,.0f} recovered across {most_recovered['count']} incidents.",
                'metric': f"₹{most_recovered['total_recovered']:,.0f}",
            })

        if success_rate >= 70:
            insights.append({
                'type': 'trend',
                'icon': '📈',
                'title': 'Agent Performance: Strong',
                'description': f"Overall success rate of {success_rate:.0f}% indicates the agent is performing well. "
                               "Prediction accuracy is improving with more data.",
                'metric': f"{success_rate:.0f}% success rate",
            })
        elif success_rate < 50:
            insights.append({
                'type': 'trend',
                'icon': '📉',
                'title': 'Agent Performance: Needs Improvement',
                'description': f"Success rate of {success_rate:.0f}% suggests the agent needs more training data. "
                               "Consider reviewing action parameters and thresholds.",
                'metric': f"{success_rate:.0f}% success rate",
            })

        return insights

    def _empty_insights(self) -> Dict:
        return {
            'summary': {
                'total_outcomes': 0,
                'success_rate': 0,
                'avg_accuracy': 0,
                'total_recovered': 0,
                'successful_actions': 0,
            },
            'strategy_performance': [],
            'incident_type_performance': [],
            'accuracy_trend': [],
            'key_insights': [{
                'type': 'info',
                'icon': '💡',
                'title': 'No Learning Data Yet',
                'description': 'Run Demo Mode scenarios and verify outcomes to start building the learning database.',
                'metric': 'Run demos',
            }],
        }

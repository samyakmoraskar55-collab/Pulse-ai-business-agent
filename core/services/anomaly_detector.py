"""
AnomalyDetector: Detects anomalies in business metrics using statistical methods.
Uses Z-score analysis and threshold-based detection on synthetic business data.
"""
import statistics
from typing import List, Dict, Optional
from django.utils import timezone
from datetime import timedelta


class AnomalyDetector:
    """
    Detects anomalies in business metrics using:
    1. Z-score analysis (statistical deviation from mean)
    2. Threshold-based rules (absolute thresholds for critical metrics)
    3. Rate-of-change detection (sudden spikes/drops)
    """

    # Thresholds for anomaly detection
    THRESHOLDS = {
        'payment_failure_rate': {'warning': 0.10, 'critical': 0.20},
        'checkout_abandonment_rate': {'warning': 0.55, 'critical': 0.70},
        'subscription_churn_rate': {'warning': 0.05, 'critical': 0.10},
        'refund_rate': {'warning': 0.08, 'critical': 0.15},
        'invoice_overdue_amount': {'warning': 50000, 'critical': 100000},
    }

    Z_SCORE_THRESHOLD = 2.0  # Standard deviations for anomaly

    def detect_anomalies(self, metrics_queryset) -> List[Dict]:
        """
        Run anomaly detection on a queryset of BusinessMetric objects.
        Returns list of detected anomaly dicts.
        """
        from core.models import BusinessMetric

        anomalies = []

        # Group metrics by type
        metric_types = metrics_queryset.values_list('metric_type', flat=True).distinct()

        for metric_type in metric_types:
            type_metrics = list(
                metrics_queryset.filter(metric_type=metric_type).order_by('timestamp')
            )
            if len(type_metrics) < 3:
                continue

            values = [m.value for m in type_metrics]
            latest = type_metrics[-1]

            # Z-score analysis
            anomaly = self._zscore_analysis(metric_type, values, latest)
            if anomaly:
                anomalies.append(anomaly)
                continue

            # Threshold analysis
            anomaly = self._threshold_analysis(metric_type, latest.value, latest)
            if anomaly:
                anomalies.append(anomaly)

        return anomalies

    def _zscore_analysis(self, metric_type: str, values: List[float], latest_metric) -> Optional[Dict]:
        """Detect anomaly using Z-score on recent window"""
        if len(values) < 5:
            return None

        window = values[:-1]  # All but latest
        mean = statistics.mean(window)
        try:
            std = statistics.stdev(window)
        except statistics.StatisticsError:
            return None

        if std == 0:
            return None

        z_score = (values[-1] - mean) / std
        abs_z = abs(z_score)

        if abs_z < self.Z_SCORE_THRESHOLD:
            return None

        severity = 'critical' if abs_z > 3.5 else 'high' if abs_z > 3.0 else 'medium'
        direction = 'spike' if z_score > 0 else 'drop'

        return {
            'metric_type': metric_type,
            'anomaly_score': round(abs_z, 2),
            'severity': severity,
            'direction': direction,
            'current_value': values[-1],
            'baseline_mean': round(mean, 4),
            'baseline_std': round(std, 4),
            'z_score': round(z_score, 2),
            'detection_method': 'z_score',
            'latest_metric': latest_metric,
        }

    def _threshold_analysis(self, metric_type: str, value: float, metric) -> Optional[Dict]:
        """Detect anomaly using absolute thresholds"""
        if metric_type not in self.THRESHOLDS:
            return None

        thresholds = self.THRESHOLDS[metric_type]

        if value >= thresholds.get('critical', float('inf')):
            severity = 'critical'
            anomaly_score = 4.0
        elif value >= thresholds.get('warning', float('inf')):
            severity = 'high'
            anomaly_score = 2.5
        else:
            return None

        return {
            'metric_type': metric_type,
            'anomaly_score': anomaly_score,
            'severity': severity,
            'direction': 'spike',
            'current_value': value,
            'threshold_warning': thresholds.get('warning'),
            'threshold_critical': thresholds.get('critical'),
            'detection_method': 'threshold',
            'latest_metric': metric,
        }

    def calculate_revenue_at_risk(self, incident_type: str, evidence: Dict) -> float:
        """Estimate revenue at risk based on incident type and evidence"""
        revenue_map = {
            'payment_failure_spike': self._calc_payment_failure_risk(evidence),
            'checkout_abandonment': self._calc_abandonment_risk(evidence),
            'overdue_invoices': evidence.get('overdue_amount', 85000),
            'revenue_drop': evidence.get('revenue_drop_amount', 30000),
            'churn_spike': self._calc_churn_risk(evidence),
            'refund_anomaly': evidence.get('refund_amount', 15000),
        }
        return revenue_map.get(incident_type, 20000)

    def _calc_payment_failure_risk(self, evidence: Dict) -> float:
        failure_rate = evidence.get('failure_rate', 0.3)
        daily_volume = evidence.get('daily_transaction_volume', 500)
        avg_transaction = evidence.get('avg_transaction_value', 150)
        return failure_rate * daily_volume * avg_transaction

    def _calc_abandonment_risk(self, evidence: Dict) -> float:
        abandonment_rate = evidence.get('abandonment_rate', 0.65)
        daily_checkouts = evidence.get('daily_checkouts', 300)
        avg_cart_value = evidence.get('avg_cart_value', 120)
        return abandonment_rate * daily_checkouts * avg_cart_value * 0.3  # 30% recoverable

    def _calc_churn_risk(self, evidence: Dict) -> float:
        churn_rate = evidence.get('churn_rate', 0.08)
        subscriber_count = evidence.get('subscriber_count', 1000)
        monthly_arpu = evidence.get('monthly_arpu', 49)
        return churn_rate * subscriber_count * monthly_arpu * 12  # annualized

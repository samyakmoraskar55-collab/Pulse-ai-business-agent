from django.db import models
from django.utils import timezone
import json


class BusinessMetric(models.Model):
    """Synthetic business data time-series"""
    METRIC_TYPES = [
        ('payment_success_rate', 'Payment Success Rate'),
        ('payment_failure_rate', 'Payment Failure Rate'),
        ('revenue_hourly', 'Hourly Revenue'),
        ('checkout_abandonment_rate', 'Checkout Abandonment Rate'),
        ('subscription_churn_rate', 'Subscription Churn Rate'),
        ('invoice_overdue_amount', 'Invoice Overdue Amount'),
        ('transaction_volume', 'Transaction Volume'),
        ('refund_rate', 'Refund Rate'),
    ]
    metric_type = models.CharField(max_length=50, choices=METRIC_TYPES)
    value = models.FloatField()
    timestamp = models.DateTimeField(default=timezone.now)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [models.Index(fields=['metric_type', 'timestamp'])]

    def __str__(self):
        return f"{self.metric_type}: {self.value} @ {self.timestamp}"


class Incident(models.Model):
    """Detected business anomaly"""
    STATUS_CHOICES = [
        ('detected', 'Detected'),
        ('investigating', 'Investigating'),
        ('simulating', 'Simulating'),
        ('deciding', 'Deciding'),
        ('awaiting_approval', 'Awaiting Approval'),
        ('acting', 'Acting'),
        ('verifying', 'Verifying'),
        ('resolved', 'Resolved'),
        ('learning', 'Learning'),
        ('closed', 'Closed'),
    ]
    SEVERITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    INCIDENT_TYPES = [
        ('payment_failure_spike', 'Payment Failure Spike'),
        ('checkout_abandonment', 'Checkout Abandonment'),
        ('overdue_invoices', 'Overdue Invoices'),
        ('revenue_drop', 'Revenue Drop'),
        ('churn_spike', 'Churn Spike'),
        ('refund_anomaly', 'Refund Anomaly'),
    ]

    title = models.CharField(max_length=200)
    incident_type = models.CharField(max_length=50, choices=INCIDENT_TYPES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='medium')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='detected')
    description = models.TextField()
    evidence = models.JSONField(default=dict)  # raw metric data
    root_cause = models.TextField(blank=True)  # LLM output
    ai_recommendation = models.TextField(blank=True)  # LLM output
    revenue_at_risk = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    recovered_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    affected_metric = models.CharField(max_length=50, blank=True)
    anomaly_score = models.FloatField(default=0.0)  # z-score or severity score
    detected_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False)
    demo_scenario = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ['-detected_at']

    def __str__(self):
        return f"[{self.severity.upper()}] {self.title}"

    def get_timeline(self):
        """Return ordered timeline of events for this incident"""
        events = []
        events.append({'stage': 'detect', 'label': 'Anomaly Detected', 'timestamp': self.detected_at.isoformat(), 'completed': True})

        actions = self.actions.order_by('created_at')
        for action in actions:
            if action.status in ['approved', 'executed', 'completed', 'verified']:
                events.append({
                    'stage': 'investigate',
                    'label': 'Root Cause Investigated',
                    'timestamp': action.created_at.isoformat(),
                    'completed': True
                })
                break

        sim = self.simulations.first()
        if sim:
            events.append({'stage': 'simulate', 'label': 'Actions Simulated', 'timestamp': sim.created_at.isoformat(), 'completed': True})

        for action in actions:
            if action.status in ['approved', 'executed', 'completed']:
                events.append({'stage': 'decide', 'label': 'Action Decided', 'timestamp': action.created_at.isoformat(), 'completed': True})
                break

        for action in actions:
            if action.status in ['executed', 'completed']:
                events.append({'stage': 'act', 'label': f'Action Executed: {action.get_action_type_display()}', 'timestamp': action.executed_at.isoformat() if action.executed_at else action.created_at.isoformat(), 'completed': True})
                break

        outcomes = self.outcomes.order_by('created_at')
        if outcomes.exists():
            outcome = outcomes.first()
            events.append({'stage': 'verify', 'label': 'Outcome Verified', 'timestamp': outcome.created_at.isoformat(), 'completed': True})
            events.append({'stage': 'learn', 'label': 'Learning Updated', 'timestamp': outcome.created_at.isoformat(), 'completed': True})

        return events


class AgentAction(models.Model):
    """Actions taken or recommended by the agent"""
    ACTION_TYPES = [
        ('retry_payment', 'Retry Payment'),
        ('offer_discount', 'Offer Discount'),
        ('send_reminder', 'Send Reminder'),
        ('escalate_to_human', 'Escalate to Human'),
        ('pause_subscription', 'Pause Subscription'),
        ('issue_refund', 'Issue Refund'),
        ('send_recovery_email', 'Send Recovery Email'),
        ('flag_for_review', 'Flag for Review'),
        ('do_nothing', 'Do Nothing'),
    ]
    STATUS_CHOICES = [
        ('recommended', 'Recommended'),
        ('awaiting_approval', 'Awaiting Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('executed', 'Executed'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    RISK_LEVELS = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
    ]

    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name='actions')
    action_type = models.CharField(max_length=50, choices=ACTION_TYPES)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='recommended')
    risk_level = models.CharField(max_length=10, choices=RISK_LEVELS, default='low')
    requires_approval = models.BooleanField(default=False)
    parameters = models.JSONField(default=dict)  # e.g., discount_pct, retry_count
    expected_recovery = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    expected_recovery_pct = models.FloatField(default=0.0)
    confidence = models.FloatField(default=0.0)  # 0-1
    reasoning = models.TextField(blank=True)
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    executed_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.CharField(max_length=100, blank=True, default='system')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_action_type_display()} for {self.incident}"


class SimulationResult(models.Model):
    """Counterfactual action simulation results"""
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name='simulations')
    action_type = models.CharField(max_length=50)
    action_label = models.CharField(max_length=100)
    estimated_recovery = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    recovery_percentage = models.FloatField(default=0.0)
    risk_score = models.FloatField(default=0.0)  # 0-1
    confidence = models.FloatField(default=0.0)  # 0-1
    reasoning = models.TextField(blank=True)
    pros = models.JSONField(default=list)
    cons = models.JSONField(default=list)
    is_recommended = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['risk_score']

    def __str__(self):
        return f"Sim: {self.action_label} → {self.recovery_percentage:.0f}% recovery"


class OutcomeLearning(models.Model):
    """Tracks predicted vs actual outcomes for learning"""
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name='outcomes')
    action = models.ForeignKey(AgentAction, on_delete=models.CASCADE, related_name='outcomes')
    predicted_recovery = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    actual_recovery = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    predicted_recovery_pct = models.FloatField(default=0.0)
    actual_recovery_pct = models.FloatField(default=0.0)
    was_successful = models.BooleanField(default=False)
    accuracy_score = models.FloatField(default=0.0)  # how close prediction was to actual
    insight = models.TextField(blank=True)  # LLM-generated learning insight
    incident_type = models.CharField(max_length=50, blank=True)
    action_type = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Outcome: {self.action_type} → {'✓' if self.was_successful else '✗'}"

    def save(self, *args, **kwargs):
        if self.incident:
            self.incident_type = self.incident.incident_type
        if self.action:
            self.action_type = self.action.action_type
        # Calculate accuracy: how close prediction was
        if self.predicted_recovery_pct > 0:
            diff = abs(self.actual_recovery_pct - self.predicted_recovery_pct)
            self.accuracy_score = max(0, 1 - (diff / max(self.predicted_recovery_pct, 1)))
        super().save(*args, **kwargs)

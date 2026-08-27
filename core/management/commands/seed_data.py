"""
Management command to seed demo data into the database.
Creates synthetic business metrics and historical outcomes for demonstration.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from decimal import Decimal
from datetime import timedelta
import random


class Command(BaseCommand):
    help = 'Seed the database with synthetic demo data for Pulse'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='Clear existing data before seeding')

    def handle(self, *args, **options):
        from core.models import BusinessMetric, Incident, AgentAction, SimulationResult, OutcomeLearning

        if options['clear']:
            self.stdout.write('Clearing existing data...')
            OutcomeLearning.objects.all().delete()
            SimulationResult.objects.all().delete()
            AgentAction.objects.all().delete()
            Incident.objects.all().delete()
            BusinessMetric.objects.all().delete()

        self.stdout.write('Seeding business metrics...')
        self._seed_metrics()

        self.stdout.write('Seeding historical incidents and outcomes...')
        self._seed_historical_incidents()

        self.stdout.write(self.style.SUCCESS('Demo data seeded successfully!'))
        self.stdout.write(f'  - Business metrics: {BusinessMetric.objects.count()}')
        self.stdout.write(f'  - Incidents: {Incident.objects.count()}')
        self.stdout.write(f'  - Outcomes: {OutcomeLearning.objects.count()}')

    def _seed_metrics(self):
        from core.models import BusinessMetric

        now = timezone.now()
        random.seed(42)  # Deterministic

        # Generate 48 hours of hourly metrics
        for hour in range(48, 0, -1):
            ts = now - timedelta(hours=hour)

            # Payment success rate - mostly normal with anomaly at hour 2
            if hour <= 3:
                payment_success = random.uniform(0.55, 0.65)  # Anomaly!
            else:
                payment_success = random.uniform(0.92, 0.98)

            BusinessMetric.objects.get_or_create(
                metric_type='payment_success_rate',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': round(payment_success, 4)}
            )

            # Payment failure rate (complement)
            BusinessMetric.objects.get_or_create(
                metric_type='payment_failure_rate',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': round(1 - payment_success, 4)}
            )

            # Hourly revenue
            base_revenue = random.uniform(8000, 12000)
            if hour <= 3:
                base_revenue *= 0.55  # Revenue drop during anomaly
            BusinessMetric.objects.get_or_create(
                metric_type='revenue_hourly',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': round(base_revenue, 2)}
            )

            # Checkout abandonment
            if 8 <= hour <= 12:
                abandonment = random.uniform(0.62, 0.72)  # Recent spike
            else:
                abandonment = random.uniform(0.38, 0.48)
            BusinessMetric.objects.get_or_create(
                metric_type='checkout_abandonment_rate',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': round(abandonment, 4)}
            )

            # Churn rate
            churn = random.uniform(0.02, 0.04)
            BusinessMetric.objects.get_or_create(
                metric_type='subscription_churn_rate',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': round(churn, 4)}
            )

            # Invoice overdue
            overdue = random.uniform(45000, 55000)
            BusinessMetric.objects.get_or_create(
                metric_type='invoice_overdue_amount',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': round(overdue, 2)}
            )

            # Transaction volume
            volume = random.randint(350, 650)
            BusinessMetric.objects.get_or_create(
                metric_type='transaction_volume',
                timestamp=ts.replace(minute=0, second=0, microsecond=0),
                defaults={'value': float(volume)}
            )

    def _seed_historical_incidents(self):
        from core.models import Incident, AgentAction, SimulationResult, OutcomeLearning
        random.seed(123)

        # Historical resolved incidents for the learning engine
        historical = [
            {
                'title': 'Payment Failure Rate Spike – Dec 15',
                'incident_type': 'payment_failure_spike',
                'severity': 'critical',
                'status': 'closed',
                'revenue_at_risk': Decimal('18500.00'),
                'recovered_revenue': Decimal('12800.00'),
                'anomaly_score': 3.8,
                'days_ago': 12,
                'action_type': 'retry_payment',
                'predicted_pct': 68.0,
                'actual_pct': 69.2,
                'successful': True,
            },
            {
                'title': 'Checkout Abandonment – Dec 10',
                'incident_type': 'checkout_abandonment',
                'severity': 'high',
                'status': 'closed',
                'revenue_at_risk': Decimal('21000.00'),
                'recovered_revenue': Decimal('7350.00'),
                'anomaly_score': 2.9,
                'days_ago': 17,
                'action_type': 'offer_discount',
                'predicted_pct': 32.0,
                'actual_pct': 35.0,
                'successful': True,
            },
            {
                'title': 'Overdue Invoices – Nov 28',
                'incident_type': 'overdue_invoices',
                'severity': 'high',
                'status': 'closed',
                'revenue_at_risk': Decimal('62000.00'),
                'recovered_revenue': Decimal('45000.00'),
                'anomaly_score': 3.5,
                'days_ago': 29,
                'action_type': 'send_reminder',
                'predicted_pct': 50.0,
                'actual_pct': 72.6,
                'successful': True,
            },
            {
                'title': 'Payment Failure Spike – Nov 20',
                'incident_type': 'payment_failure_spike',
                'severity': 'high',
                'status': 'closed',
                'revenue_at_risk': Decimal('15000.00'),
                'recovered_revenue': Decimal('9200.00'),
                'anomaly_score': 3.1,
                'days_ago': 37,
                'action_type': 'retry_payment',
                'predicted_pct': 65.0,
                'actual_pct': 61.3,
                'successful': True,
            },
            {
                'title': 'Churn Spike – Nov 15',
                'incident_type': 'churn_spike',
                'severity': 'high',
                'status': 'closed',
                'revenue_at_risk': Decimal('35000.00'),
                'recovered_revenue': Decimal('10500.00'),
                'anomaly_score': 2.8,
                'days_ago': 42,
                'action_type': 'offer_discount',
                'predicted_pct': 35.0,
                'actual_pct': 30.0,
                'successful': False,
            },
            {
                'title': 'Checkout Abandonment – Nov 5',
                'incident_type': 'checkout_abandonment',
                'severity': 'medium',
                'status': 'closed',
                'revenue_at_risk': Decimal('14000.00'),
                'recovered_revenue': Decimal('3640.00'),
                'anomaly_score': 2.4,
                'days_ago': 52,
                'action_type': 'send_reminder',
                'predicted_pct': 22.0,
                'actual_pct': 26.0,
                'successful': True,
            },
            {
                'title': 'Overdue Invoices – Oct 25',
                'incident_type': 'overdue_invoices',
                'severity': 'high',
                'status': 'closed',
                'revenue_at_risk': Decimal('47000.00'),
                'recovered_revenue': Decimal('39000.00'),
                'anomaly_score': 3.2,
                'days_ago': 63,
                'action_type': 'escalate_to_human',
                'predicted_pct': 72.0,
                'actual_pct': 83.0,
                'successful': True,
            },
            {
                'title': 'Revenue Drop – Oct 18',
                'incident_type': 'revenue_drop',
                'severity': 'medium',
                'status': 'closed',
                'revenue_at_risk': Decimal('28000.00'),
                'recovered_revenue': Decimal('8960.00'),
                'anomaly_score': 2.6,
                'days_ago': 70,
                'action_type': 'send_reminder',
                'predicted_pct': 28.0,
                'actual_pct': 32.0,
                'successful': True,
            },
        ]

        now = timezone.now()

        for h in historical:
            days_ago = h.pop('days_ago')
            action_type = h.pop('action_type')
            predicted_pct = h.pop('predicted_pct')
            actual_pct = h.pop('actual_pct')
            successful = h.pop('successful')

            created_at = now - timedelta(days=days_ago)

            incident = Incident.objects.create(
                description=f"Historical incident: {h['title']}",
                evidence={
                    'detection_method': 'z_score',
                    'anomaly_score': h['anomaly_score'],
                },
                detected_at=created_at,
                resolved_at=created_at + timedelta(hours=random.randint(2, 8)),
                root_cause=f"Detected anomaly in {h['incident_type'].replace('_', ' ')} metrics.",
                ai_recommendation=f"Action taken: {action_type.replace('_', ' ')}",
                is_demo=False,
                **h
            )

            action = AgentAction.objects.create(
                incident=incident,
                action_type=action_type,
                status='completed',
                risk_level='medium',
                requires_approval=False,
                parameters={},
                expected_recovery=incident.revenue_at_risk * Decimal(str(predicted_pct / 100)),
                expected_recovery_pct=predicted_pct,
                confidence=0.80 + random.uniform(-0.1, 0.1),
                reasoning='Historical action',
                result={'recovered_amount': float(incident.recovered_revenue)},
                created_at=created_at + timedelta(minutes=30),
                executed_at=created_at + timedelta(hours=1),
            )

            actual_amount = float(incident.revenue_at_risk) * (actual_pct / 100)
            accuracy = max(0, 1 - abs(actual_pct - predicted_pct) / max(predicted_pct, 1))

            OutcomeLearning.objects.create(
                incident=incident,
                action=action,
                predicted_recovery=incident.revenue_at_risk * Decimal(str(predicted_pct / 100)),
                actual_recovery=Decimal(str(round(actual_amount, 2))),
                predicted_recovery_pct=predicted_pct,
                actual_recovery_pct=actual_pct,
                was_successful=successful,
                accuracy_score=round(accuracy, 3),
                insight=f"{'Successful' if successful else 'Partial'} outcome: {action_type.replace('_', ' ')} achieved {actual_pct:.1f}% recovery.",
                incident_type=incident.incident_type,
                action_type=action_type,
                created_at=created_at + timedelta(hours=3),
            )

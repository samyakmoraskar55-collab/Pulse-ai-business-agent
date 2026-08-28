"""
Unit tests for Pulse core business logic.
Tests anomaly detection, simulation, decision engine, and learning engine.
"""
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch, MagicMock

from core.models import BusinessMetric, Incident, AgentAction, SimulationResult, OutcomeLearning
from core.services.anomaly_detector import AnomalyDetector
from core.services.simulator import Simulator
from core.services.decision_engine import DecisionEngine
from core.services.verification_engine import VerificationEngine
from core.services.learning_engine import LearningEngine
from core.services.action_executor import ActionExecutor
from core.services.llm_service import LLMService


class AnomalyDetectorTests(TestCase):
    def setUp(self):
        self.detector = AnomalyDetector()
        now = timezone.now()

        # Create normal baseline metrics
        for i in range(20, 5, -1):
            BusinessMetric.objects.create(
                metric_type='payment_failure_rate',
                value=0.04 + (0.01 * (i % 3)),  # Normal range 0.04-0.06
                timestamp=now - timedelta(hours=i),
            )

        # Create anomalous metric
        BusinessMetric.objects.create(
            metric_type='payment_failure_rate',
            value=0.42,  # Spike!
            timestamp=now - timedelta(hours=1),
        )

    def test_zscore_detects_spike(self):
        """Z-score analysis should detect payment failure spike"""
        metrics = BusinessMetric.objects.filter(metric_type='payment_failure_rate')
        anomalies = self.detector.detect_anomalies(metrics)
        self.assertTrue(len(anomalies) > 0, "Should detect at least one anomaly")
        anomaly = anomalies[0]
        self.assertEqual(anomaly['metric_type'], 'payment_failure_rate')
        self.assertIn(anomaly['severity'], ['high', 'critical'])
        self.assertGreater(anomaly['anomaly_score'], self.detector.Z_SCORE_THRESHOLD)

    def test_threshold_detection(self):
        """Threshold analysis should detect when value exceeds critical threshold"""
        metric = BusinessMetric.objects.create(
            metric_type='checkout_abandonment_rate',
            value=0.75,  # Above critical threshold of 0.70
            timestamp=timezone.now(),
        )
        anomaly = self.detector._threshold_analysis('checkout_abandonment_rate', 0.75, metric)
        self.assertIsNotNone(anomaly)
        self.assertEqual(anomaly['severity'], 'critical')

    def test_no_anomaly_for_normal_values(self):
        """Should not detect anomaly for values within normal range"""
        metric = BusinessMetric.objects.create(
            metric_type='checkout_abandonment_rate',
            value=0.40,  # Below warning threshold
            timestamp=timezone.now(),
        )
        anomaly = self.detector._threshold_analysis('checkout_abandonment_rate', 0.40, metric)
        self.assertIsNone(anomaly)

    def test_revenue_at_risk_calculation(self):
        """Revenue at risk should be calculated correctly"""
        evidence = {
            'failure_rate': 0.40,
            'daily_transaction_volume': 500,
            'avg_transaction_value': 150,
        }
        risk = self.detector.calculate_revenue_at_risk('payment_failure_spike', evidence)
        self.assertAlmostEqual(risk, 0.40 * 500 * 150, places=0)


class SimulatorTests(TestCase):
    def setUp(self):
        self.simulator = Simulator()
        self.incident = Incident.objects.create(
            title='Test Payment Failure',
            incident_type='payment_failure_spike',
            severity='critical',
            status='detected',
            description='Test incident',
            evidence={'failure_rate': 0.35},
            revenue_at_risk=Decimal('20000.00'),
        )

    def test_simulation_returns_multiple_options(self):
        """Simulation should return at least 3 action options"""
        results = self.simulator.simulate(self.incident)
        self.assertGreaterEqual(len(results), 3)

    def test_simulation_has_recommended_action(self):
        """Exactly one simulation result should be recommended"""
        results = self.simulator.simulate(self.incident)
        recommended = [r for r in results if r['is_recommended']]
        self.assertEqual(len(recommended), 1)

    def test_simulation_recovery_within_bounds(self):
        """All recovery percentages should be within reasonable bounds"""
        results = self.simulator.simulate(self.incident)
        for r in results:
            self.assertGreaterEqual(r['recovery_percentage'], 0)
            self.assertLessEqual(r['recovery_percentage'], 100)
            self.assertGreaterEqual(r['confidence'], 0)
            self.assertLessEqual(r['confidence'], 1)

    def test_simulation_has_pros_and_cons(self):
        """All simulations should have pros and cons lists"""
        results = self.simulator.simulate(self.incident)
        for r in results:
            self.assertIsInstance(r['pros'], list)
            self.assertIsInstance(r['cons'], list)
            self.assertGreater(len(r['pros']), 0)
            self.assertGreater(len(r['cons']), 0)

    def test_do_nothing_has_lowest_recovery(self):
        """Do-nothing option should have lowest recovery"""
        results = self.simulator.simulate(self.incident)
        do_nothing = next((r for r in results if r['action_type'] == 'do_nothing'), None)
        if do_nothing:
            others = [r for r in results if r['action_type'] != 'do_nothing']
            max_other_recovery = max(r['recovery_percentage'] for r in others) if others else 0
            self.assertLess(do_nothing['recovery_percentage'], max_other_recovery)

    def test_simulation_deterministic(self):
        """Same incident should produce same simulation results"""
        results1 = self.simulator.simulate(self.incident)
        results2 = self.simulator.simulate(self.incident)
        self.assertEqual(
            [r['action_type'] for r in results1],
            [r['action_type'] for r in results2]
        )


class DecisionEngineTests(TestCase):
    def setUp(self):
        self.engine = DecisionEngine()
        self.incident = Incident.objects.create(
            title='Test Incident',
            incident_type='payment_failure_spike',
            severity='high',
            status='deciding',
            description='Test',
            evidence={},
            revenue_at_risk=Decimal('15000.00'),
        )

    def test_high_risk_action_requires_approval(self):
        """High-risk actions (refund, escalate) should always require approval"""
        self.assertTrue(self.engine._requires_approval('issue_refund', 0.1, 'low'))
        self.assertTrue(self.engine._requires_approval('escalate_to_human', 0.1, 'low'))

    def test_low_risk_action_auto_approved(self):
        """Send reminder should never require approval"""
        self.assertFalse(self.engine._requires_approval('send_reminder', 0.05, 'critical'))

    def test_decision_selects_recommended(self):
        """Decision should select the recommended simulation result"""
        sim_results = [
            {'action_type': 'retry_payment', 'is_recommended': True, 'estimated_recovery': 13500,
             'recovery_percentage': 68.0, 'risk_score': 0.15, 'confidence': 0.87, 'action_label': 'Retry'},
            {'action_type': 'do_nothing', 'is_recommended': False, 'estimated_recovery': 2000,
             'recovery_percentage': 10.0, 'risk_score': 0.05, 'confidence': 0.95, 'action_label': 'Monitor'},
        ]
        decision = self.engine.decide(self.incident, sim_results)
        self.assertEqual(decision['action_type'], 'retry_payment')

    def test_risk_classification(self):
        """Risk level should be classified correctly"""
        self.assertEqual(self.engine._classify_risk('issue_refund', 0.1), 'high')
        self.assertEqual(self.engine._classify_risk('offer_discount', 0.25), 'medium')
        self.assertEqual(self.engine._classify_risk('send_reminder', 0.05), 'low')


class ActionExecutorTests(TestCase):
    def setUp(self):
        self.executor = ActionExecutor()
        self.incident = Incident.objects.create(
            title='Test Incident',
            incident_type='payment_failure_spike',
            severity='critical',
            status='acting',
            description='Test',
            evidence={'failed_transactions': 100, 'avg_transaction_value': 150, 'affected_customers': 100},
            revenue_at_risk=Decimal('15000.00'),
        )
        self.action = AgentAction.objects.create(
            incident=self.incident,
            action_type='retry_payment',
            status='approved',
            risk_level='low',
            requires_approval=False,
            parameters={'failed_transactions': 100, 'retry_strategy': 'exponential_backoff'},
            expected_recovery=Decimal('10000.00'),
            expected_recovery_pct=65.0,
            confidence=0.87,
        )

    def test_retry_payment_returns_result(self):
        """Retry payment should return valid execution result"""
        result = self.executor.execute(self.action, self.incident)
        self.assertEqual(result['action'], 'retry_payment')
        self.assertEqual(result['status'], 'completed')
        self.assertTrue(result['simulated'])
        self.assertIn('recovered_amount', result)
        self.assertGreater(result['recovered_amount'], 0)

    def test_result_includes_message(self):
        """Execution result should always include a message"""
        result = self.executor.execute(self.action, self.incident)
        self.assertIn('message', result)
        self.assertGreater(len(result['message']), 10)


class VerificationEngineTests(TestCase):
    def setUp(self):
        self.engine = VerificationEngine()
        self.incident = Incident.objects.create(
            title='Test Incident',
            incident_type='payment_failure_spike',
            severity='critical',
            status='verifying',
            description='Test',
            evidence={},
            revenue_at_risk=Decimal('20000.00'),
            recovered_revenue=Decimal('12000.00'),
        )
        self.action = AgentAction.objects.create(
            incident=self.incident,
            action_type='retry_payment',
            status='executed',
            risk_level='low',
            requires_approval=False,
            parameters={},
            expected_recovery=Decimal('13000.00'),
            expected_recovery_pct=65.0,
            confidence=0.87,
            result={'recovered_amount': 12000.0},
        )

    def test_verify_returns_comparison(self):
        """Verification should return predicted vs actual comparison"""
        result = self.engine.verify(self.incident, self.action, {'recovered_amount': 12000.0})
        self.assertIn('predicted_recovery', result)
        self.assertIn('actual_recovery', result)
        self.assertIn('accuracy_score', result)
        self.assertIn('was_successful', result)

    def test_accuracy_score_within_bounds(self):
        """Accuracy score should be between 0 and 1"""
        result = self.engine.verify(self.incident, self.action, {'recovered_amount': 12000.0})
        self.assertGreaterEqual(result['accuracy_score'], 0)
        self.assertLessEqual(result['accuracy_score'], 1)

    def test_health_score_computation(self):
        """Health score should be between 10 and 100"""
        incidents = Incident.objects.all()
        health = self.engine.compute_health_score(incidents)
        self.assertIn('overall_score', health)
        self.assertGreaterEqual(health['overall_score'], 10)
        self.assertLessEqual(health['overall_score'], 100)
        self.assertIn(health['status'], ['healthy', 'warning', 'critical'])


class LearningEngineTests(TestCase):
    def setUp(self):
        self.engine = LearningEngine()

    def test_empty_insights_returned_when_no_data(self):
        """Learning engine should return empty insights gracefully"""
        insights = self.engine.get_learning_insights()
        self.assertIn('summary', insights)
        self.assertEqual(insights['summary']['total_outcomes'], 0)
        self.assertIn('key_insights', insights)

    def test_insights_with_data(self):
        """Learning engine should generate insights from outcome data"""
        incident = Incident.objects.create(
            title='Test', incident_type='payment_failure_spike', severity='high',
            status='closed', description='Test', evidence={},
            revenue_at_risk=Decimal('10000.00'), recovered_revenue=Decimal('7000.00'),
        )
        action = AgentAction.objects.create(
            incident=incident, action_type='retry_payment', status='completed',
            risk_level='low', requires_approval=False, parameters={},
            expected_recovery=Decimal('6500.00'), expected_recovery_pct=65.0, confidence=0.87,
        )
        OutcomeLearning.objects.create(
            incident=incident, action=action,
            predicted_recovery=Decimal('6500.00'), actual_recovery=Decimal('7000.00'),
            predicted_recovery_pct=65.0, actual_recovery_pct=70.0,
            was_successful=True, accuracy_score=0.92,
            insight='Test insight', incident_type='payment_failure_spike', action_type='retry_payment',
        )
        insights = self.engine.get_learning_insights()
        self.assertEqual(insights['summary']['total_outcomes'], 1)
        self.assertEqual(insights['summary']['success_rate'], 100.0)


class LLMServiceTests(TestCase):
    def test_fallback_returns_valid_investigation(self):
        """LLM fallback should return valid investigation result"""
        service = LLMService()
        service.use_llm = False  # Force fallback

        result = service._fallback_investigate('payment_failure_spike', {'failure_rate': 0.40}, 'critical')
        self.assertIn('root_cause', result)
        self.assertIn('recommendation', result)
        self.assertIn('confidence', result)
        self.assertGreater(len(result['root_cause']), 20)
        self.assertFalse(result['using_llm'])

    def test_all_incident_types_have_fallback(self):
        """All incident types should have a deterministic fallback"""
        service = LLMService()
        incident_types = [
            'payment_failure_spike', 'checkout_abandonment', 'overdue_invoices',
            'revenue_drop', 'churn_spike', 'refund_anomaly'
        ]
        for itype in incident_types:
            result = service._fallback_investigate(itype, {}, 'high')
            self.assertIn('root_cause', result, f"Missing root_cause for {itype}")
            self.assertIn('recommendation', result, f"Missing recommendation for {itype}")

    def test_learning_insight_generated(self):
        """Should generate learning insight for all outcome types"""
        service = LLMService()
        service.use_llm = False
        insight = service._fallback_learning_insight('retry_payment', 'payment_failure_spike', 65.0, 70.0, True)
        self.assertIsInstance(insight, str)
        self.assertGreater(len(insight), 20)


class APITests(TestCase):
    def test_dashboard_api(self):
        """Dashboard API should return 200 with required fields"""
        response = self.client.get('/api/dashboard/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('revenue_at_risk', data)
        self.assertIn('active_incidents', data)
        self.assertIn('agent_success_rate', data)
        self.assertIn('health_score', data)

    def test_incident_list_api(self):
        """Incident list API should return 200"""
        response = self.client.get('/api/incidents/')
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json(), list)

    def test_demo_scenarios_api(self):
        """Demo scenarios API should return list of scenarios with rupee formatting"""
        response = self.client.get('/api/demo/scenarios/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('scenarios', data)
        self.assertEqual(len(data['scenarios']), 3)
        for s in data['scenarios']:
            self.assertIn('₹', s['description'])

    def test_run_demo_scenario(self):
        """Running a demo scenario should create an incident"""
        response = self.client.post(
            '/api/demo/run-scenario/',
            {'scenario': 'payment_failure_spike'},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('incident', data)

    def test_run_demo_invalid_scenario(self):
        """Invalid scenario should return 400"""
        response = self.client.post(
            '/api/demo/run-scenario/',
            {'scenario': 'invalid_scenario'},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 400)

    def test_learning_api(self):
        """Learning API should return 200 with summary"""
        response = self.client.get('/api/learning/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('summary', data)
        self.assertIn('key_insights', data)

    def test_full_workflow(self):
        """Test the complete Detect → Investigate → Simulate → Decide → Act → Verify → Learn workflow"""
        # 1. Create demo incident
        response = self.client.post(
            '/api/demo/run-scenario/',
            {'scenario': 'payment_failure_spike'},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        incident_id = response.json()['incident']['id']

        # 2. Verify investigation happened
        response = self.client.get(f'/api/incidents/{incident_id}/')
        self.assertEqual(response.status_code, 200)
        incident_data = response.json()
        self.assertNotEqual(incident_data['root_cause'], '')

        # 3. Execute action
        response = self.client.post(
            f'/api/incidents/{incident_id}/execute-action/',
            {},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)

        # 4. Verify outcome
        response = self.client.post(
            f'/api/incidents/{incident_id}/verify/',
            {},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        verify_data = response.json()
        self.assertTrue(verify_data['success'])
        self.assertIn('verification', verify_data)
        self.assertIn('insight', verify_data)


class AdminPanelTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        self.admin_user = User.objects.create_superuser('admin_test', 'admin@example.com', 'testpass123')
        self.client.force_login(self.admin_user)

    def test_admin_pages_render(self):
        """Admin pages should render with 200 status code without context copy errors"""
        urls = [
            '/admin/',
            '/admin/auth/group/',
            '/admin/auth/group/add/',
            '/admin/auth/user/',
            '/admin/auth/user/add/',
            '/admin/core/incident/',
            '/admin/core/incident/add/',
        ]
        for url in urls:
            response = self.client.get(url, HTTP_HOST='localhost')
            self.assertEqual(response.status_code, 200, f"Failed for {url}")

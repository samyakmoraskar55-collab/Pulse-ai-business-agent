from django.urls import path
from . import views

urlpatterns = [
    path('dashboard/', views.dashboard, name='api-dashboard'),
    path('incidents/', views.incident_list, name='api-incidents'),
    path('incidents/<int:pk>/', views.incident_detail, name='api-incident-detail'),
    path('incidents/<int:pk>/investigate/', views.investigate_incident, name='api-investigate'),
    path('incidents/<int:pk>/simulate/', views.simulate_incident, name='api-simulate'),
    path('incidents/<int:pk>/approve-action/', views.approve_action, name='api-approve-action'),
    path('incidents/<int:pk>/execute-action/', views.execute_action, name='api-execute-action'),
    path('incidents/<int:pk>/verify/', views.verify_outcome, name='api-verify'),
    path('learning/', views.learning_insights, name='api-learning'),
    path('demo/scenarios/', views.demo_scenarios, name='api-demo-scenarios'),
    path('demo/run-scenario/', views.run_demo_scenario, name='api-run-demo'),
]

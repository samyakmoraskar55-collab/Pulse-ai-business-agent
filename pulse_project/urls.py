from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('core.urls')),
    path('', TemplateView.as_view(template_name='dashboard.html'), name='dashboard'),
    path('api/index.py', TemplateView.as_view(template_name='dashboard.html')),
    path('api/index', TemplateView.as_view(template_name='dashboard.html')),
    path('incident/<int:incident_id>/', TemplateView.as_view(template_name='incident_detail.html'), name='incident_detail'),
    path('learning/', TemplateView.as_view(template_name='learning.html'), name='learning'),
    path('demo/', TemplateView.as_view(template_name='demo.html'), name='demo'),
]

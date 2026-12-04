from django.urls import path
from . import views
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("cards/", views.cards, name="cards"),
    path("resumo/", views.resumo, name="resumo"),
    path("upload/", views.upload, name="upload"),
    path("api/notas/", views.api_notas, name="api_notas"),
    path("api/notas/<int:pk>/editar/", views.api_editar, name="api_editar"),
    path("api/fluxo/", views.api_fluxo, name="api_fluxo"),
    path("assistente/", views.assistente, name="assistente"),
]

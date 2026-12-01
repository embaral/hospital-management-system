from django.urls import path

from hospital.api import views

urlpatterns = [
    path("auth/login", views.LoginView.as_view()),
    path("auth/me", views.MeView.as_view()),
    path("wards", views.WardListView.as_view()),
    path("patients", views.PatientCollectionView.as_view()),
    path("patients/<int:patient_id>", views.PatientDetailView.as_view()),
    path("patients/<int:patient_id>/diagnosis", views.PatientDiagnosisView.as_view()),
    path("patients/<int:patient_id>/timeline", views.PatientTimelineView.as_view()),
    path("patients/<int:patient_id>/vitals", views.PatientVitalsView.as_view()),
    path("patients/<int:patient_id>/prescriptions", views.PatientPrescriptionsView.as_view()),
    path("patients/<int:patient_id>/visits", views.PatientVisitsView.as_view()),
    path("prescriptions/<int:prescription_id>/administrations", views.AdministrationView.as_view()),
]

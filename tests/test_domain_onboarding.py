from src.domain_onboarding import Appointment, notification_for


def test_notification_keeps_patient_action_and_appointment_context():
    appointment = Appointment("patient@example.com", "Mina", "Dr. Rao", "2026-11-04 09:30", "https://clinic.example/manage/1")

    message = notification_for(appointment)

    assert message == {
        "to": "patient@example.com",
        "subject": "Appointment confirmed with Dr. Rao",
        "body": "Hi Mina, your appointment with Dr. Rao is confirmed for 2026-11-04 09:30. Manage it here: https://clinic.example/manage/1",
    }

from django import forms
from .models import IncidentCase

class IncidentCaseForm(forms.ModelForm):
    class Meta:
        model = IncidentCase
        fields = ["occurred_at", "received_at", "device", "lot", "serial", "description", "patient_pseudonym"]
        widgets = {
            "occurred_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "received_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "description": forms.Textarea(attrs={"rows": 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

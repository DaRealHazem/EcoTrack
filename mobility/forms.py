from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Trip


class TripForm(forms.ModelForm):
    class Meta:
        model = Trip
        fields = ["mode", "distance", "date", "note"]
        widgets = {
            "mode": forms.Select(attrs={"class": "form-control"}),
            "distance": forms.NumberInput(
                attrs={"class": "form-control", "min": "0.1", "max": "1000", "step": "0.1"}
            ),
            "date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"class": "form-control", "type": "date"},
            ),
            "note": forms.TextInput(attrs={"class": "form-control", "maxlength": "60"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self:
            if field.errors:
                field.field.widget.attrs["aria-invalid"] = "true"
                field.field.widget.attrs["aria-describedby"] = f"{field.auto_id}-errors"


class RegisterForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["username"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self:
            field.field.widget.attrs["class"] = "form-control"
            descriptions = []
            if field.help_text:
                descriptions.append(f"{field.auto_id}-help")
            if field.errors:
                descriptions.append(f"{field.auto_id}-errors")
                field.field.widget.attrs["aria-invalid"] = "true"
            if descriptions:
                field.field.widget.attrs["aria-describedby"] = " ".join(descriptions)


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self:
            field.field.widget.attrs["class"] = "form-control"
            if field.errors or self.non_field_errors():
                field.field.widget.attrs["aria-invalid"] = "true"
                field.field.widget.attrs["aria-describedby"] = (
                    "login-errors" if self.non_field_errors() else f"{field.auto_id}-errors"
                )
            if field.errors:
                field.field.widget.attrs["aria-invalid"] = "true"
                field.field.widget.attrs["aria-describedby"] = f"{field.auto_id}-errors"

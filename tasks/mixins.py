"""Mixins for the tasks application."""
from django.contrib.auth.mixins import UserPassesTestMixin


class OwnerRequiredMixin(UserPassesTestMixin):
    """Mixin that ensures only the owner can access the view."""

    def test_func(self):
        """Check if the current user is the owner of the object."""
        obj = self.get_object()
        return obj.user == self.request.user

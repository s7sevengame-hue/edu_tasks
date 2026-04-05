"""Mixins for the tasks application."""
from django.contrib.auth.mixins import UserPassesTestMixin


class OwnerRequiredMixin(UserPassesTestMixin):
    """Mixin that ensures only the owner or a staff member can edit/delete.

    - If the object has an author, only that author may access.
    - For legacy objects (no author), only staff members may access.
    """

    def test_func(self):
        """Check if the current user is the owner or staff."""
        obj = self.get_object()
        # Legacy objects: only staff can edit/delete
        if obj.author is None:
            return self.request.user.is_staff
        return obj.author == self.request.user

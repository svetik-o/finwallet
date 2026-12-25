from rest_framework import permissions


def is_manager_or_staff(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser or user.groups.filter(name="Manager").exists()))

class IsManagerOrStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return is_manager_or_staff(request.user)

class IsOwnerOrParticipant(permissions.BasePermission):
    def has_permission(self, request, view):
        return(bool(request.user and request.user.is_authenticated))

    def has_object_permission(self, request, view, obj):
        if hasattr(obj, "owner"):
            return obj.owner == request.user

        if hasattr(obj, "from_account"):
            return obj.from_account.owner == request.user or obj.to_account.owner == request.user
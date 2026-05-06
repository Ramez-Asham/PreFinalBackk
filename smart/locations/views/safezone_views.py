from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import Http404

from locations.models import SafeZone
from users.models import User
from locations.serializers import SafeZoneSerializer, LinkChildSerializer
from shared.permissions import IsParent


class SafeZoneView(APIView):
    """
    POST, GET, DELETE operations for SafeZones.
    Protected by IsParent permission.
    """
    permission_classes = [IsParent]

    def post(self, request):
        serializer = SafeZoneSerializer(data=request.data)
        if serializer.is_valid():
            dependent_email = serializer.validated_data.get('dependent_email').lower()
            
            if dependent_email not in request.user.linked_dependents:
                return Response({"error": "Unauthorized to create zone for this dependent."},
                                status=status.HTTP_403_FORBIDDEN)

            zone = serializer.save()
            return Response({"message": "Safe zone created", "zone_id": str(zone.id)},
                            status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        # Get dependent users by email
        dependent_users = User.objects(email__in=request.user.linked_dependents)
        zones = SafeZone.objects(dependent_id__in=dependent_users)
        serializer = SafeZoneSerializer(zones, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, zone_id=None):
        if not zone_id:
            return Response({"error": "Zone ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        zone = SafeZone.objects(id=zone_id).first()
        if not zone:
            raise Http404("Safe zone not found")

        # Check if the dependent's email is in linked_dependents
        dependent_email = zone.dependent_id.email
        if dependent_email not in request.user.linked_dependents:
            return Response({"error": "Unauthorized to delete this zone."},
                            status=status.HTTP_403_FORBIDDEN)

        zone.delete()
        return Response({"message": "Safe zone deleted"}, status=status.HTTP_204_NO_CONTENT)


class LinkChildView(APIView):
    """
    POST /api/link-child/
    Allows a user with IsParent permissions to link a child.
    """
    permission_classes = [IsParent]

    def post(self, request):
        serializer = LinkChildSerializer(data=request.data)
        if serializer.is_valid():
            dependent_email = serializer.validated_data['dependent_email'].lower()
            child = User.objects(email=dependent_email).first()

            if not child:
                return Response({"error": "User with that email not found."},
                                status=status.HTTP_404_NOT_FOUND)

            if dependent_email in request.user.linked_dependents:
                return Response({"error": "This dependent is already linked to you."},
                                status=status.HTTP_400_BAD_REQUEST)

            # Link parent -> dependent
            request.user.linked_dependents.append(dependent_email)
            request.user.save()
            
            # Link dependent -> parent (back-reference)
            child.linked_parents.append(request.user.email)
            child.save()

            return Response({"message": "Dependent successfully linked."}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

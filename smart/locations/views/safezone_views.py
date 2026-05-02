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
            dep_id = request.data.get('dependent_id')
            child_ref = User.objects(id=dep_id).first()
            
            if not child_ref or child_ref not in request.user.linked_dependents:
                return Response({"error": "Unauthorized to create zone for this child."}, 
                                status=status.HTTP_403_FORBIDDEN)
                                
            zone = serializer.save()
            return Response({"message": "Safe zone created", "zone_id": str(zone.id)}, 
                            status=status.HTTP_201_CREATED)
                            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        child_refs = request.user.linked_dependents
        zones = SafeZone.objects(dependent_id__in=child_refs)
        serializer = SafeZoneSerializer(zones, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, zone_id=None):
        if not zone_id:
            return Response({"error": "Zone ID is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        zone = SafeZone.objects(id=zone_id).first()
        if not zone:
            raise Http404("Safe zone not found")
            
        child_ref = zone.dependent_id
        if child_ref not in request.user.linked_dependents:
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
            child_id = serializer.validated_data['child_id']
            child = User.objects(id=child_id).first()
            
            if child in request.user.linked_dependents:
                return Response({"error": "Child is already linked to this parent."}, 
                                status=status.HTTP_400_BAD_REQUEST)
                                
            request.user.linked_dependents.append(child)
            request.user.save()
            
            return Response({"message": "Child successfully linked."}, status=status.HTTP_200_OK)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

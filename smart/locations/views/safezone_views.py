from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import Http404
import logging

from locations.models import SafeZone
from locations.serializers import SafeZoneSerializer, LinkChildSerializer
from rest_framework.permissions import IsAuthenticated
from shared.permissions import IsParentOrAdmin
from users.models import User, DependentProfile, UserRelationship

logger = logging.getLogger(__name__)





class SafeZoneView(APIView):
    """
    POST, GET, DELETE operations for SafeZones.
    Protected by IsParent permission.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if getattr(request.user, 'role', '') not in ('parent', 'admin'):
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        serializer = SafeZoneSerializer(data=request.data)
        if serializer.is_valid():
            dependent_id = serializer.validated_data.get('dependent_id')
            dependent = User.objects(id=dependent_id).first()

            if not dependent or dependent.email not in request.user.linked_dependents:
                return Response({"error": "Unauthorized to create zone for this dependent."},
                                status=status.HTTP_403_FORBIDDEN)

            zone = serializer.save()
            return Response({"message": "Safe zone created", "zone_id": str(zone.id)},
                            status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        if getattr(request.user, 'role', '') in ('child', 'visually_impaired'):
            zones = SafeZone.objects(dependent_id=request.user)
            serializer = SafeZoneSerializer(zones, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        child_id = request.query_params.get('child_id')

        if child_id:
            dependent = User.objects(id=child_id).first()
            if not dependent or dependent.email not in request.user.linked_dependents:
                return Response({"error": "Unauthorized to view zones for this dependent."},
                                status=status.HTTP_403_FORBIDDEN)
            zones = SafeZone.objects(dependent_id=dependent)
        else:
            dependents = User.objects(email__in=request.user.linked_dependents)
            zones = SafeZone.objects(dependent_id__in=dependents)

        serializer = SafeZoneSerializer(zones, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, zone_id=None):
        if getattr(request.user, 'role', '') not in ('parent', 'admin'):
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        if not zone_id:
            return Response({"error": "Zone ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        zone = SafeZone.objects(id=zone_id).first()
        if not zone:
            raise Http404("Safe zone not found")

        dependent_email = zone.dependent_id.email
        if dependent_email not in request.user.linked_dependents:
            return Response({"error": "Unauthorized to update this zone."},
                            status=status.HTTP_403_FORBIDDEN)

        serializer = SafeZoneSerializer(zone, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Safe zone updated", "zone_id": str(zone.id)},
                            status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, zone_id=None):
        if getattr(request.user, 'role', '') not in ('parent', 'admin'):
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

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
        return Response({"message": "Safe zone deleted"}, status=status.HTTP_200_OK)





class LinkedChildrenView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        dependent_users = User.objects(email__in=request.user.linked_dependents)
        children_data = []
        for child in dependent_users:
            profile = DependentProfile.objects(user_id=child, parent_id=request.user).first()
            children_data.append({
                'id': str(child.id),
                'email': child.email,
                'name': child.full_name,
                'role': child.role,
                'tracking_enabled': profile.tracking_enabled if profile else False,
            })
        return Response(children_data, status=status.HTTP_200_OK)


class LinkChildView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logger.info(f"LinkChildView.post called with data: {request.data}")
        serializer = LinkChildSerializer(data=request.data)
        if not serializer.is_valid():
            logger.error(f"Serializer validation failed: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        dependent_email = serializer.validated_data['dependent_email'].lower()
        child = User.objects(email=dependent_email).first()

        if not child:
            return Response(
                {'error': 'User with that email not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if dependent_email in request.user.linked_dependents:
            return Response(
                {'error': 'This dependent is already linked to you.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 1. Update User email lists
        request.user.linked_dependents.append(dependent_email)
        request.user.save()

        child.linked_parents.append(request.user.email)
        child.save()

        # 2. Create DependentProfile
        existing_profile = DependentProfile.objects(
            user_id=child, parent_id=request.user
        ).first()

        if not existing_profile:
            DependentProfile(
                user_id      = child,
                parent_id    = request.user,
                profile_type = child.role if child.role in ('visually_impaired', 'child', 'elderly') else 'child',
                tracking_enabled = True,
            ).save()

        # 3. Create UserRelationship
        existing_rel = UserRelationship.objects(
            caregiver_id=request.user, dependent_id=child
        ).first()

        if not existing_rel:
            UserRelationship(
                caregiver_id      = request.user,
                dependent_id      = child,
                relationship_type = 'parent',
                can_track         = True,
                can_manage_alerts = True,
            ).save()

        return Response({
            'message':         'Dependent successfully linked.',
            'parent':          request.user.email,
            'dependent':       dependent_email,
            'profile_created': not bool(existing_profile),
        }, status=status.HTTP_200_OK)
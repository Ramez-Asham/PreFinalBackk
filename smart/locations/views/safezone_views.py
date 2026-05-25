from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import Http404
import logging

from locations.models import SafeZone
from locations.serializers import SafeZoneSerializer, LinkChildSerializer
from rest_framework.permissions import IsAuthenticated
from users.models import User, DependentProfile, UserRelationship
from users.models import User, DependentProfile, UserRelationship

logger = logging.getLogger(__name__)


def _is_caregiver(caregiver, dependent):
    """True if caregiver has a UserRelationship as caregiver for dependent."""
    return UserRelationship.objects(
        caregiver_id=caregiver, dependent_id=dependent
    ).first() is not None


class SafeZoneView(APIView):
    """
    POST, GET, PUT, DELETE operations for SafeZones.
    Only the caregiver (link initiator) can manage zones for a dependent.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SafeZoneSerializer(data=request.data)
        if serializer.is_valid():
            dependent_id = serializer.validated_data.get('dependent_id')
            dependent = User.objects(id=dependent_id).first()

            if not dependent or (request.user.id != dependent.id and not _is_caregiver(request.user, dependent)):
                return Response({"error": "Unauthorized to create zone for this user."},
                                status=status.HTTP_403_FORBIDDEN)

            zone = serializer.save()
            return Response({"message": "Safe zone created", "zone_id": str(zone.id)},
                            status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        child_id = request.query_params.get('child_id')

        if child_id:
            dependent = User.objects(id=child_id).first()
            if not dependent or (request.user.id != dependent.id and not _is_caregiver(request.user, dependent)):
                return Response({"error": "Unauthorized to view zones for this user."},
                                status=status.HTTP_403_FORBIDDEN)
            zones = SafeZone.objects(dependent_id=dependent)
        else:
            # Only return safe zones where request.user is the dependent (own) OR a caregiver
            own_zones = SafeZone.objects(dependent_id=request.user)
            caregiver_rels = UserRelationship.objects(caregiver_id=request.user)
            dependent_ids = [rel.dependent_id for rel in caregiver_rels]
            caregiver_zones = SafeZone.objects(dependent_id__in=dependent_ids) if dependent_ids else []
            zones = list(own_zones) + list(caregiver_zones)

        serializer = SafeZoneSerializer(zones, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, zone_id=None):
        if not zone_id:
            return Response({"error": "Zone ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        zone = SafeZone.objects(id=zone_id).first()
        if not zone:
            raise Http404("Safe zone not found")

        dependent = zone.dependent_id
        if request.user.id != dependent.id and not _is_caregiver(request.user, dependent):
            return Response({"error": "Unauthorized to update this zone."},
                            status=status.HTTP_403_FORBIDDEN)

        serializer = SafeZoneSerializer(zone, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Safe zone updated", "zone_id": str(zone.id)},
                            status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, zone_id=None):
        if not zone_id:
            return Response({"error": "Zone ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        zone = SafeZone.objects(id=zone_id).first()
        if not zone:
            raise Http404("Safe zone not found")

        dependent = zone.dependent_id
        if request.user.id != dependent.id and not _is_caregiver(request.user, dependent):
            return Response({"error": "Unauthorized to delete this zone."},
                            status=status.HTTP_403_FORBIDDEN)

        zone.delete()
        return Response({"message": "Safe zone deleted"}, status=status.HTTP_200_OK)


class LinkedUsersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Return users linked via UserRelationship where request.user is caregiver OR dependent
        caregiving = UserRelationship.objects(caregiver_id=request.user)
        dependent_ids = [rel.dependent_id for rel in caregiving]
        dependents = User.objects(id__in=[str(u.id) for u in dependent_ids]) if dependent_ids else []

        # Also users where request.user is the dependent (they linked me as caregiver)
        cared_by = UserRelationship.objects(dependent_id=request.user)
        caregiver_ids = [rel.caregiver_id for rel in cared_by]
        caregivers = User.objects(id__in=[str(u.id) for u in caregiver_ids]) if caregiver_ids else []

        linked_users = list(dependents) + list(caregivers)
        users_data = []
        for user in linked_users:
            profile = DependentProfile.objects(user_id=user, parent_id=request.user).first()
            direction = 'caregiver' if UserRelationship.objects(caregiver_id=request.user, dependent_id=user).first() else 'dependent'
            users_data.append({
                'id': str(user.id),
                'email': user.email,
                'name': user.full_name,
                'role': user.role,
                'direction': direction,
                'tracking_enabled': profile.tracking_enabled if profile else False,
            })
        return Response(users_data, status=status.HTTP_200_OK)


class LinkUserView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logger.info(f"LinkUserView.post called with data: {request.data}")
        serializer = LinkChildSerializer(data=request.data)
        if not serializer.is_valid():
            logger.error(f"Serializer validation failed: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        other_email = serializer.validated_data['email']
        other_user = User.objects(email=other_email).first()

        if not other_user:
            return Response(
                {'error': 'User with that email not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if other_email in getattr(request.user, 'linked_dependents', []) or other_email in getattr(request.user, 'linked_parents', []):
            return Response(
                {'error': 'This user is already linked to you.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 1. Update User email lists (initiator is caregiver)
        if other_email not in request.user.linked_dependents:
            request.user.linked_dependents.append(other_email)
        request.user.save()

        if request.user.email not in other_user.linked_parents:
            other_user.linked_parents.append(request.user.email)
        other_user.save()

        # 2. Create DependentProfile only for hierarchical roles (optional/generic migration)
        existing_profile = None
        if other_user.role in ('visually_impaired', 'child', 'elderly'):
            existing_profile = DependentProfile.objects(
                user_id=other_user, parent_id=request.user
            ).first()
            if not existing_profile:
                DependentProfile(
                    user_id      = other_user,
                    parent_id    = request.user,
                    profile_type = other_user.role,
                    tracking_enabled = True,
                ).save()

        # 3. Create UserRelationship — initiator is the caregiver (no reverse)
        existing_rel = UserRelationship.objects(
            caregiver_id=request.user, dependent_id=other_user
        ).first()
        if not existing_rel:
            UserRelationship(
                caregiver_id      = request.user,
                dependent_id      = other_user,
                relationship_type = 'linked',
                can_track         = True,
                can_manage_alerts = True,
            ).save()

        return Response({
            'message':     'User successfully linked.',
            'user':        request.user.email,
            'linked_user': other_email,
            'profile_created': not bool(existing_profile),
        }, status=status.HTTP_200_OK)
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from datetime import timedelta
import datetime

from users.models import User, DependentProfile
from emergency.models import Incident
from ai_features.models import ObstacleLog

class DashboardStatsView(APIView):
    # Depending on your app, you might want to uncomment this if only authenticated users should see the dashboard
    # permission_classes = [IsAuthenticated]

    def get(self, request):
        # 1. Total users
        total_users = User.objects.count()

        # 2. Children monitored (dependent/child accounts)
        children_monitored = DependentProfile.objects.count()

        # 3. Emergency cases (recent incidents, e.g., active or last 30 days)
        # Using all cases for now, or could filter by status='active'
        emergency_cases = Incident.objects.count()

        # 4. AI events (Total obstacle logs/detections)
        ai_events = ObstacleLog.objects.count()

        # 5. Chart Data (Today's AI detections grouped by 3-hour blocks)
        # Using aggregation pipeline
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        pipeline = [
            {"$match": {"timestamp": {"$gte": today_start}}},
            {
                "$project": {
                    # Divide the hour by 3 and floor it to get 3-hour blocks (0 for 0-2, 1 for 3-5, etc.)
                    "block": {"$floor": {"$divide": [{"$hour": "$timestamp"}, 3]}}
                }
            },
            {
                "$group": {
                    "_id": "$block",
                    "count": {"$sum": 1}
                }
            },
            {"$sort": {"_id": 1}}
        ]

        raw_chart_data = list(ObstacleLog.objects.aggregate(pipeline))
        
        # Map blocks back to human-readable strings
        # block 0 -> "12am", block 1 -> "3am", block 2 -> "6am", block 3 -> "9am"
        # block 4 -> "12pm", block 5 -> "3pm", block 6 -> "6pm", block 7 -> "9pm"
        block_labels = {
            0: "12am", 1: "3am", 2: "6am", 3: "9am",
            4: "12pm", 5: "3pm", 6: "6pm", 7: "9pm"
        }

        # Initialize chart data with 0s for all blocks to ensure a complete chart
        chart_data_dict = {label: 0 for label in block_labels.values()}
        
        for item in raw_chart_data:
            block_idx = int(item.get("_id", 0))
            if block_idx in block_labels:
                label = block_labels[block_idx]
                chart_data_dict[label] = item.get("count", 0)

        # Format as list of dicts for the frontend
        chart_data = [{"time": k, "count": v} for k, v in chart_data_dict.items()]

        # 6. Recent Logs (5 most recent alerts from emergency app)
        recent_logs_qs = Incident.objects.order_by('-created_at').limit(5)
        recent_logs = []
        for log in recent_logs_qs:
            recent_logs.append({
                # If there's an actual alert_type in your models, use that instead.
                # Incident model defaults to 'active'/'resolved' status.
                "alert_type": "Emergency Alert" if log.status == "active" else "Resolved Alert",
                "timestamp": log.created_at.strftime('%Y-%m-%d %I:%M %p')
            })

        return Response({
            "total_users": total_users,
            "children_monitored": children_monitored,
            "emergency_cases": emergency_cases,
            "ai_events": ai_events,
            "chart_data": chart_data,
            "recent_logs": recent_logs
        })
